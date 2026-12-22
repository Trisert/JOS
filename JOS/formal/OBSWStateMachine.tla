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
(*   - the BMS snapshot is abstracted to the SoC band returned by         *)
(*     bms_soc_band() split at B_OPOK: UNKNOWN, SCRIT, CRIT, COMMOK,     *)
(*     OK (b_commok < soc < b_opok; bms_soc_allows_payload() false) and   *)
(*     OPOK (valid soc >= b_opok; bms_soc_allows_payload() true);         *)
(*   - the band is an environment variable that may change at any time    *)
(*     (1 Hz refresh / battery discharge);                                 *)
(*   - the two boot latches (boot-CRC image trust, SRAM2 parity latch)    *)
(*     are nondeterministic at boot and monotone for the rest of the boot;*)
(*   - LastStates persistence failures are not modelled (they never veto a *)
(*     transition: try_transition() commits anyway).                       *)
(*                                                                         *)
(* State numbering follows JOS/docs/arch/README.md: s0 OFF, s1 INIT,      *)
(* s2 CRIT, s3 READY, s4 ACTIVE.                                          *)
(*                                                                         *)
(* Assumptions: ground-command paths are modelled only after boot         *)
(* (state /= OFF, see ExitState); the TEC HK handler is only reachable     *)
(* when a MAC verifier is installed (comms_ttc_mac_verify() rejects a NULL *)
(* verifier, fail closed).                                                *)
(***************************************************************************)

EXTENDS Naturals, TLC

States == 0..4
OFF == 0
INIT == 1
CRIT == 2
READY == 3
ACTIVE == 4

Bands == {"UNKNOWN", "SCRIT", "CRIT", "COMMOK", "OK", "OPOK"}
LowBands == {"SCRIT", "CRIT", "COMMOK"}   (* bms_soc_is_low() *)

Triggers == {"BOOT", "ANTENNA_DONE", "GROUND",
             "BATTERY_LOW", "BATTERY_OK", "IMAGE_CRC_FAIL", "SRAM2_PARITY"}

(* try_transition() return codes, collapsed to the three outcomes that
   matter for the state: refused, committed (recorded or not), already. *)
REFUSED == 0
COMMITTED == 1
ALREADY == 2

VARIABLES
    state,            (* obsw_state.current_state                        *)
    band,             (* SoC band of the cached snapshot                 *)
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
              ELSE IF state = CRIT /\ band = "OPOK" THEN COMMITTED
              ELSE REFUSED
    ELSE IF target = ACTIVE
         THEN IF state = READY THEN COMMITTED
              ELSE IF state = CRIT /\ band = "OPOK" /\ trigger = "GROUND"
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
(* a low band forces CRIT from any state; in CRIT, a valid snapshot at or  *)
(* above B_OPOK (band OPOK) moves back to READY. UNKNOWN is not "low"     *)
(* (bms_soc_is_low()), so a lost EPS link never produces a battery fault.  *)
(***************************************************************************)
BatteryCheck ==
    IF state = OFF
    THEN UNCHANGED vars        (* the task loop runs only after boot *)
    ELSE IF band \in LowBands
         THEN Apply(CRIT, "BATTERY_LOW")
         ELSE IF state = CRIT /\ band = "OPOK"
              THEN Apply(READY, "BATTERY_OK")
              ELSE UNCHANGED vars

EnvSetBand(b) ==
    /\ band' = b
    /\ UNCHANGED << state, img_ok, parity_latched, ever_booted,
                    last_from, last_to, last_band, last_trigger, last_latched,
                    exit_prev, exit_old, exit_new, exit_ok >>

Next ==
    \/ Apply(INIT, "BOOT")                        (* state_machine_task boot *)
    \/ (state = INIT /\ ~img_ok /\
        Apply(CRIT, "IMAGE_CRC_FAIL"))            (* enter_safe_state CRC    *)
    \/ (state = INIT /\ parity_latched /\
        Apply(CRIT, "SRAM2_PARITY"))              (* enter_safe_state parity *)
    \/ Apply(READY, "ANTENNA_DONE")               (* boot, deploy done       *)
    \/ Apply(ACTIVE, "GROUND")                    (* COMMS_TC_ACTIVATE_PAYLOAD *)
    \/ Apply(READY, "GROUND")                     (* COMMS_TC_EXIT_STATE     *)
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
    { <<OFF, INIT>>, <<INIT, READY>>, <<INIT, CRIT>>,
      <<CRIT, READY>>, <<CRIT, ACTIVE>>, <<READY, ACTIVE>>, <<READY, CRIT>>,
      <<ACTIVE, CRIT>> }
LegalTransitions == (last_from /= last_to) => <<last_from, last_to>> \in LegalPairs

(* s2 -> s3 requires a VALID snapshot at or above B_OPOK. *)
RecoveryNeedsValidSoc ==
    (last_to = READY /\ last_from = CRIT) => last_band = "OPOK"

(* s2 -> s4 requires a ground command AND a valid snapshot >= B_OPOK. *)
CritToActiveNeedsGroundAndSoc ==
    (last_to = ACTIVE /\ last_from = CRIT)
        => (last_band = "OPOK" /\ last_trigger = "GROUND")

(***************************************************************************)
(* Liveness properties.                                                    *)
(***************************************************************************)

(* A persistent low band reaches CRIT (WF on the 10 Hz battery check). *)
LowBatteryEventuallyCrit ==
    (band \in LowBands) ~> (state = CRIT \/ band \notin LowBands)

(* From CRIT with a valid snapshot at or above B_OPOK (band OPOK) that STAYS
   valid with no latch held, the machine eventually leaves CRIT (normally
   through check_battery_autonomous() to READY; a committed ground
   transition can also leave CRIT). The property is checked at every state
   with an outer [], and the persistence condition is an inner [] at that
   state: a valid band present for one refresh and lost in the next does
   not have to be acted on (inner antecedent false). *)
RecoveryEventuallyReady ==
    []( (state = CRIT /\ band = "OPOK" /\ img_ok /\ ~parity_latched)
        => ([](band = "OPOK" /\ img_ok /\ ~parity_latched)
            => <>(state /= CRIT)) )

(***************************************************************************)
(* Properties expected to FAIL on the current code: each one is the        *)
(* statement of an SPF / comms requirement the code does not implement.    *)
(***************************************************************************)

(* SPF r.658/r.824: entering payload operation needs SoC >= B_OPOK. The
   CRIT -> ACTIVE arc enforces it; the READY -> ACTIVE arc has no SoC gate
   at all (try_transition(), "if (current == READY) ok = 1"), so a ground
   ACTIVATE_PAYLOAD from READY commits on an UNKNOWN or low battery. Fails. *)
ReadyToActiveNeedsValidSoc ==
    (last_to = ACTIVE /\ last_from = READY) => last_band = "OPOK"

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
   naming the wrong origin still moves the machine. Reachable only once a
   MAC verifier is installed; the default seam rejects every frame. *)
ExitStateHonorsOld ==
    (exit_ok /\ exit_new /= exit_prev) => exit_old = exit_prev

=============================================================================
