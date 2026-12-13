# Onboarding review — spi_dma_sched.h / test_spi_dma.c

**Autrice:** Ana Maria Draghici
**Verdetto: Comment**

**Riassunto:** il calcolo dei chunk è corretto e il codice è semplice da testare su PC. Il punto debole è il timeout: con clock o prescaler a 0 restituisce in silenzio solo il margine, troppo corto per un chunk grande. Nei test mancano i confini successivi a `0xFFFF`.

## Domande guida

**1. I test coprono il messaggio che finisce esattamente sul confine `0xFFFF`?**
Sì, il primo confine: `0xFFFF` → 1 chunk e `0xFFFF + 1` (65536) → 2 chunk. Non sono testati i confini successivi.

**2. Il timeout derivato dal baud può scadere prima che il DMA finisca?**
Nel caso di riferimento (80 MHz, prescaler 8, 65535 byte, margine 25 ms) no: servono ~52,4 ms e il timeout è ~77 ms. Può però scadere prima se, per esempio, `pclk_hz` o `presc_div` valgono 0; o se `margin_ms` è molto basso, ma dipende da cosa passa il chiamante.

## spi_dma_sched.h (`JOS/App/comms/spi_dma_sched.h`)

- 🟠 **Con clock o prescaler a 0 il timeout diventa solo il margine** (righe 39–41): la funzione restituisce `margin_ms` (25 ms). Per un chunk da 65535 byte a 10 Mbit/s ne servono ~52, quindi un DMA corretto verrebbe visto come scaduto. Non viene segnalato nessun errore e il comportamento non è scritto nel commento. Probabilmente nel codice reale questi valori non sono mai 0.
- 🟢 **Header semplice e testabile** (righe 1–47): nessuna dipendenza da HAL, RadioLib o FreeRTOS, quindi si testa su PC con Ceedling. L'aritmetica a 64 bit evita overflow in `len + chunk_max - 1` e in `wire_ms`, e c'è la guardia contro la divisione per zero.

## test_spi_dma.c (`JOS/test/test/test_spi_dma.c`)

- 🟡 **Mancano i confini successivi** (righe 13–44): nessun test per `2 * 0xFFFF` (→ 2 chunk) e `2 * 0xFFFF + 1` (→ 3 chunk). Facendo il calcolo a mano la formula è giusta, ma se in futuro qualcuno la modifica e sbaglia proprio lì, i test non se ne accorgerebbero.
- 🟢 **Casi limite e riferimenti numerici chiari** (righe 13–68): sono coperti `len = 0`, `1`, `0xFFFF`, `0xFFFF + 1` e `chunk_max = 0`. I commenti spiegano da dove arrivano i valori (80 MHz / 8 = 10 Mbit/s, 52,4 ms + 25 ms ≈ 77 ms) e il test con prescaler 256 verifica che il timeout cresca con il baud più lento.