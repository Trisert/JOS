# Onboarding review — spi_dma_sched.h / test_spi_dma.c

**Autore:** Ana Maria Draghici  
**Verdetto: Comment** — review esplorativa di onboarding: nessun bug critico bloccante rilevato; le criticità riguardano il calcolo/validazione dei parametri di timeout e le lacune di copertura nei test.

## Domanda guida
- **Messaggio che finisce sul confine `0xFFFF`?** Sì, sul primo confine: `test_dma_chunk_count_exact_max_is_one_chunk` verifica `0xFFFF` → `1` chunk e `test_dma_chunk_count_max_plus_one_is_two_chunks` verifica `0x10000` (`65536`) → `2` chunk. Mancano multipli esatti maggiori (es. `0x1FFFE` = `2 * 0xFFFF` → `2` chunk) e il controllo pratico dello slicing/residuo nel chiamante.
- **Il timeout derivato dal baud può scadere prima che il DMA finisca?** Con `80 MHz` / `8` (`10 Mbit/s`) e `margin_ms = 25` su `65535` byte no (`~52,4 ms` sul filo + `25 ms` margine). Può però scadere prima della fine se `margin_ms` è `0` o troppo basso rispetto a latenza/overhead reale, se la divisione intera tronca a `0` il tempo sul filo su trasferimenti brevi,  o se `presc_div` non corrisponde a quello programmato.

## spi_dma_sched.h (`JOS/App/comms/spi_dma_sched.h`)


- 🟡 **Possibile overflow vicino a `SIZE_MAX` su host a 64 bit** (righe 24–26): `(uint64_t)len + (uint64_t)chunk_max - 1U` evita l'overflow a 32 bit nei casi ordinari, ma con `len` prossimo a `SIZE_MAX` su sistemi a 64 bit può andare in overflow.
- 🟢 **Header puro senza dipendenze e guardie contro la divisione per zero** (righe 1–47): privo di dipendenze da HAL, RadioLib o FreeRTOS, testabile su host con Ceedling, con aritmetica intermedia a 64 bit e controlli su `chunk_max == 0U`, `pclk_hz == 0U` e `presc_div == 0U`.

## test_spi_dma.c (`JOS/test/test/test_spi_dma.c`)

- 🟡 **Casi limite e di timeout non coperti nei test** (righe 13–75): mancano test con `margin_ms = 0` o margine minimo/insufficiente (tutti usano `25U`), multipli successivi di `0xFFFF` come `0x1FFFE` (`→ 2` chunk) e `0x1FFFF` (`→ 3` chunk), `chunk_max` piccolo (es. `1U`), `len` vicini a `SIZE_MAX`/`UINT32_MAX`, e `chunk_len = 0U` o `chunk_len > 0xFFFFU` sul timeout; migliora la completezza della suite, ma di per sé l'assenza del test non è un bug di correttezza o sicurezza.
- 🟢 **Confini iniziali, guardie a zero e valori di riferimento verificati** (righe 13–75): coperti `len = 0`, `1`, `0xFFFF`, `0x10000` (`65536`), `chunk_max = 0`, `pclk_hz = 0`, `presc_div = 0` e scala con prescaler lento (`256` vs `8`), con riferimenti numerici coerenti (`~52,4 ms` + `25 ms` ≈ `77 ms`).
