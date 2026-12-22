--------------------------- MODULE OBSWStateMachine ---------------------------
(***************************************************************************)
(* Abstract TLA+ model of the JOS operational mode machine.               *)
(*                                                                         *)
(* Source under test: JOS/App/obsw/state_machine.c                        *)
(*   try_transition()            (transition legality + SoC gates)        *)
(*   check_battery_autonomous()  (10 Hz autonomous battery check)         *)
(*   state_machine_request_transition()                                   *)
(* Source of the ground-command path: JOS/App/comms/comms.c               *)
(*   comms_ttc_hk_exit_state()   (TEC HK exit-state, 2-byte old/new)      *)
(*                                                                         *)
(* The model is an over-approximation of the code, not a rewrite of it:   *)
(*   - the BMS snapshot is abstracted to the SoC BAND returned by         *)
(*     bms_soc_band() (bms.h): UNKNOWN, SCRIT, CRIT, COMMOK, OK;          *)
(*   - band is an environment variable that may change at any time        *)
(*     (1 Hz refresh / battery discharge);                                 *)
(*   - the two boot latches (boot-CRC image trust, SRAM2 parity latch)    *)
(*     are nondeterministic at boot and monotone for the rest of the boot;*)
(*   - LastStates persistence failures are not modelled (they never veto a *)
(*     transition: try_transition() commits anyway).                       *)
(*                                                                         *)
(* State numbering follows JOS/docs/arch/README.md: s0 OFF, s1 INIT,      *)
(* s2 CRIT, s3 READY, s4 ACTIVE.                                          *)
(***************************************************************************)

EXTENDS Naturals, TLC

States == 0..4
OFF == 0
INIT == 1
CRIT == 2
READY == 3
ACTIVE == 4

Bands == {"UNKNOWN", "SCRIT", "CRIT", "COMMOK", "OK"}
LowBands == {"SCRIT", "CRIT", "COMMOK"}   (* bms_soc_is_low() *)

Triggers == {"BOOT", "ANTENNA_DONE", "GROUND", "TASK_COMPLETE",
             "BATTERY_LOW", "BATTERY_OK"}

(* try_transition() return codes, collapsed to the three outcomes that
   matter for the state: refused, committed (recorded or not), already. *)
REFUSED == 0
COMMITTED == 1
ALREADY == 2

VARIABLES
    state,            (* obsw_state.current_state                        *)
    band,             (* bms_soc_band() of the cached snapshot           *)
    img_ok,           (* boot_crc_image_trusted()                        *)
    parity_latched,   (* parity_safe_latched                             *)
    ever_booted,      (* state has left OFF in this boot                 *)
    last_from,        (* history of the last committed transition        *)
    last_to,
    last_band,        (* SoC band at the moment of that transition       *)
    last_trigger,
    last_latched,     (* latch state at the moment of that transition    *)
    exit_prev,        (* state before the last HK exit-state request     *)
    exit_old,         (* old_state byte of that request                  *)
    exit_new,         (* new_state byte of that request                  *)
    exit_ok           (* the handler returned TEC_OK (not refused)       *)

vars == << state, band, img_ok, parity_latched, ever_booted,
          last_from, last_to, last_band, last_trigger, last_latched,
          exit_prev, exit_old, exit_new, exit_ok >>

(***************************************************************************)
(* Boot: the snapshot is always invalid at boot (soc=0, valid=false,      *)
(* state_machine.c:70-86) so band = "UNKNOWN"; the two latches are        *)
(* whatever the boot sequence found (CRC check, reset-stable parity       *)
(* finding).                                                               *)
(***************************************************************************)
Init ==
    /\ state = OFF
    /\ band = "UNKNOWN"
    /\ img_ok \in BOOLEAN
    /\ parity_latched \in BOOLEAN
    /\ ever_booted = FALSE
    /\ last_from = OFF /\ last_to = OFF /\ last_band = "UNKNOWN"
    /\ last_trigger = "BOOT" /\ last_latched = FALSE
    /\ exit_prev = OFF /\ exit_old = OFF /\ exit_new = OFF /\ exit_ok = FALSE

(***************************************************************************)
(* try_transition(target, trigger): the four lines of state_machine.c      *)
(* that decide whether a transition is legal. Latch confinement is checked *)
(* first, then the per-target gate.                                        *)
(***************************************************************************)
Verdict(target, trigger) ==
    IF (~img_ok \/ parity_latched) /\ target /= CRIT /\ target /= INIT
    THEN REFUSED
    ELSE IF target = INIT
         THEN IF state = OFF THEN COMMITTED ELSE REFUSED
    ELSE IF target = CRIT
         THEN IF state = CRIT THEN ALREADY ELSE COMMITTED
    ELSE IF target = READY
         THEN IF state = INIT THEN COMMITTED
              ELSE IF state = CRIT /\ band = "OK" THEN COMMITTED
              ELSE REFUSED
    ELSE IF target = ACTIVE
         THEN IF state = READY THEN COMMITTED
              ELSE IF state = CRIT /\ band = "OK" /\ trigger = "GROUND"
                   THEN COMMITTED
              ELSE REFUSED
    ELSE REFUSED          (* STATE_OFF: "cannot transition to OFF in flight" *)

(***************************************************************************)
(* One committed transition: state moves, and the history snapshot is     *)
(* updated so transition properties can be written as invariants.         *)
(***************************************************************************)
Apply(target, trigger) ==
    LET v == Verdict(target, trigger)
    IN IF v = REFUSED
       THEN UNCHANGED vars
       ELSE IF v = ALREADY
            THEN UNCHANGED vars
            ELSE /\ state' = target
                 /\ last_from' = state
                 /\ last_to' = target
                 /\ last_band' = band
                 /\ last_trigger' = trigger
                 /\ last_latched' = (~img_ok \/ parity_latched)
                 /\ ever_booted' = (ever_booted \/ (target = INIT))
                 /\ UNCHANGED << band, img_ok, parity_latched,
                                 exit_prev, exit_old, exit_new, exit_ok >>

(***************************************************************************)
(* comms_ttc_hk_exit_state(): validates old_state/new_state range and      *)
(* old_state /= new_state, then calls request_transition(new_state,       *)
(* TRIGGER_GROUND_CMD). It never compares old_state with the CURRENT      *)
(* state -- that omission is what ExitStateHonorsOld below tests.          *)
(***************************************************************************)
ExitState(old, new) ==
    /\ state /= OFF     (* comms runs after the state machine has booted *)
    /\ old \in States /\ new \in States /\ old /= new
    /\ LET v == Verdict(new, "GROUND")
           pre == state
       IN /\ state' = IF v = COMMITTED THEN new ELSE state
          /\ exit_prev' = pre
          /\ exit_old' = old
          /\ exit_new' = new
          /\ exit_ok' = (v /= REFUSED)
          /\ IF v = COMMITTED
             THEN /\ last_from' = pre
                  /\ last_to' = new
                  /\ last_band' = band
                  /\ last_trigger' = "GROUND"
                  /\ last_latched' = (~img_ok \/ parity_latched)
                  /\ ever_booted' = (ever_booted \/ (new = INIT))
             ELSE /\ UNCHANGED << last_from, last_to, last_band,
                                   last_trigger, last_latched, ever_booted >>
          /\ UNCHANGED << band, img_ok, parity_latched >>

(***************************************************************************)
(* check_battery_autonomous(), as called from the task loop (after boot):  *)
(* a low band forces CRIT from any state; in CRIT, a valid band OK moves  *)
(* back to READY. UNKNOWN is not "low" (bms_soc_is_low()), so a lost EPS  *)
(* link never produces a battery fault.                                    *)
(***************************************************************************)
BatteryCheck ==
    IF state = OFF
    THEN UNCHANGED vars        (* the task loop runs only after boot *)
    ELSE IF band \in LowBands
         THEN Apply(CRIT, "BATTERY_LOW")
         ELSE IF state = CRIT /\ band = "OK"
              THEN Apply(READY, "BATTERY_OK")
              ELSE UNCHANGED vars

EnvSetBand(b) ==
    /\ band' = b
    /\ UNCHANGED << state, img_ok, parity_latched, ever_booted,
                    last_from, last_to, last_band, last_trigger, last_latched,
                    exit_prev, exit_old, exit_new, exit_ok >>

Next ==
    \/ Apply(INIT, "BOOT")                        (* state_machine_task boot *)
    \/ Apply(READY, "ANTENNA_DONE")               (* boot, deploy done       *)
    \/ Apply(ACTIVE, "GROUND")                    (* COMMS_TC_ACTIVATE_PAYLOAD *)
    \/ Apply(READY, "TASK_COMPLETE")              (* defined, never dispatched *)
    \/ \E old, new \in States: old /= new /\ ExitState(old, new)
    \/ BatteryCheck
    \/ \E b \in Bands: EnvSetBand(b)

(* Fairness: the boot action is taken once OFF is left behind; the 10 Hz
   battery check runs whenever it is enabled (SF, not WF: the 1 Hz snapshot
   refresh can change the band between two checks, so the check is enabled
   intermittently rather than continuously). Everything else is free to
   stutter, which is what lets the liveness properties below fail when the
   code offers no way out of a state. *)
Spec == Init /\ [][Next]_vars
             /\ WF_vars(Apply(INIT, "BOOT"))
             /\ SF_vars(BatteryCheck)

(***************************************************************************)
(* Safety invariants (expected to hold).                                   *)
(***************************************************************************)
TypeOK ==
    /\ state \in States /\ band \in Bands
    /\ img_ok \in BOOLEAN /\ parity_latched \in BOOLEAN
    /\ ever_booted \in BOOLEAN
    /\ last_from \in States /\ last_to \in States /\ last_band \in Bands
    /\ last_trigger \in Triggers /\ last_latched \in BOOLEAN
    /\ exit_prev \in States /\ exit_old \in States /\ exit_new \in States
    /\ exit_ok \in BOOLEAN

(* s0 is left once and never re-entered: no action targets OFF. *)
NoReturnToOff == state = OFF => ~ever_booted

(* Boot-CRC untrusted or SRAM2 parity latch confines the machine to s1/s2. *)
LatchConfinement ==
    (~img_ok \/ parity_latched) /\ state /= OFF => state \in {INIT, CRIT}

(* The same statement for the last committed transition (catches a latch
   that was set before the transition committed). *)
LatchedTransitionConfined == last_latched => last_to \in {INIT, CRIT}

(* Only the implemented arcs of try_transition() can ever commit. *)
LegalPairs ==
    { <<OFF, INIT>>, <<OFF, CRIT>>, <<INIT, READY>>, <<INIT, CRIT>>,
      <<CRIT, READY>>, <<CRIT, ACTIVE>>, <<READY, ACTIVE>>, <<READY, CRIT>>,
      <<ACTIVE, CRIT>> }
LegalTransitions == (last_from /= last_to) => <<last_from, last_to>> \in LegalPairs

(* s2 -> s3 requires a VALID snapshot at or above B_OPOK. *)
RecoveryNeedsValidSoc ==
    (last_to = READY /\ last_from = CRIT) => last_band = "OK"

(* s2 -> s4 requires a ground command AND a valid snapshot >= B_OPOK. *)
CritToActiveNeedsGroundAndSoc ==
    (last_to = ACTIVE /\ last_from = CRIT)
        => (last_band = "OK" /\ last_trigger = "GROUND")

(***************************************************************************)
(* Liveness properties.                                                    *)
(***************************************************************************)

(* A persistent low band reaches CRIT (WF on the 10 Hz battery check). *)
LowBatteryEventuallyCrit ==
    (band \in LowBands) ~> (state = CRIT \/ band \notin LowBands)

(* From CRIT, a valid band OK that STAYS valid with no latch held reaches
   READY. The antecedent is "always", not a single sample: the 1 Hz snapshot
   refresh may present a valid band for one refresh and lose it in the next,
   so an instantaneous "CRIT and OK now => eventually READY" would be a
   property of the environment, not of the code. *)
RecoveryEventuallyReady ==
    ([](state = CRIT /\ band = "OK" /\ img_ok /\ ~parity_latched)) => <>(state /= CRIT)

(***************************************************************************)
(* Properties expected to FAIL on the current code: each one is the        *)
(* statement of an SPF / comms requirement the code does not implement.    *)
(***************************************************************************)

(* SPF r.658/r.824: entering payload operation needs SoC >= B_OPOK. The
   CRIT -> ACTIVE arc enforces it; the READY -> ACTIVE arc has no SoC gate
   at all (try_transition(), "if (current == READY) ok = 1"), so a ground
   ACTIVATE_PAYLOAD from READY commits on an UNKNOWN or low battery. Fails. *)
ReadyToActiveNeedsValidSoc ==
    (last_to = ACTIVE /\ last_from = READY) => last_band = "OK"

(* SPF Tab. 3.21: s4 -> s3 on task completion. Fails: TRIGGER_TASK_COMPLETE
   is defined in obsw_types.h but try_transition() has no s4 -> s3 arc, and
   ground EXIT_STATE from ACTIVE is refused too. *)
ActiveEventuallyLeaves ==
    (state = ACTIVE) ~> (state /= ACTIVE)

(* SPF r.824 / r.658: payload operation needs SoC >= B_OPOK. From READY,
   try_transition(ACTIVE) has no SoC gate, so a ground ACTIVATE_PAYLOAD
   enters ACTIVE on an UNKNOWN battery; because bms_soc_is_low() is false
   for UNKNOWN, the autonomous check then never fires and ACTIVE is
   absorbing. This is the as-built condition while bms_poll() returns -1. *)
ActiveWithUnknownSoCIsSticky ==
    (state = ACTIVE /\ band = "UNKNOWN") ~> (state /= ACTIVE)

(* TEC HK exit-state: old_state is range-checked and old /= new is checked,
   but old_state is never compared with the current state. Fails: a request
   naming the wrong origin still moves the machine. *)
ExitStateHonorsOld ==
    (exit_ok /\ exit_new /= exit_prev) => exit_old = exit_prev

=============================================================================
