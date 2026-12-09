# Exercise bank review — expansion to 30 questions (2026-12-09)

Every new question (ex07–ex31) was reviewed with Gemini (`gemini-3.5-flash` via the custom.gemini connector) before being admitted to the bank. The reviewer was asked to verify, per question: (1) the marked answer is unambiguously correct in real S7-1200 / industrial practice, (2) no other option is also arguably correct, (3) the explanation is technically accurate. Strict rule applied: any question not returned as a clean "ok" was dropped, not patched over.

Result: 24 of 25 candidate questions admitted; 1 dropped. Bank total: 6 original + 24 new = 30.

## Admitted questions (verdict: ok)

| id | topic | reviewer note |
|----|-------|---------------|
| ex07 | Jog and continuous control | Accurate description of standard relay/PLC seal-in circuit behavior. |
| ex08 | Forward-reverse interlock | Standard definition and behavior of electrical contactor interlocking. |
| ex09 | Forward-reverse interlock | Correct definition of double interlocking in motor control circuits. |
| ex10 | Sequential start-stop control | Series AND logic contact arrangement is technically sound. |
| ex11 | Sequential start-stop control | TON implementation for automatic sequence delay is standard IEC 61131-3 logic. |
| ex12 | TOF off-delay timer | TOF timing behavior matches IEC 61131-3 / S7-1200 execution specification. |
| ex13 | TP pulse timer | TP timer pulse behavior is accurately described. |
| ex14 | CTD down counter | CTD calculation (10 - 7 = 3, Q=FALSE since CV > 0) is standard IEC 61131-3 behavior. |
| ex16 | Analog scaling | NORM_X and SCALE_X math is correct (13824 / 27648 * 10 = 5.0 bar). |
| ex17 | Analog scaling | On a 4-20 mA input (4 mA = raw 0), negative raw values indicate current below 4 mA, characteristic of a wire break or transmitter failure. |
| ex18 | PID control basics | The integral (I) action eliminates steady-state offset in PID control. |
| ex19 | PID control basics | Option 1 correctly identifies derivative kick caused by setpoint changes as the reason derivative action is applied to PV. |
| ex20 | PROFINET diagnostics | Option 0 is correct; PROFINET IO device name mismatch prevents relationship establishment despite physical link. |
| ex21 | PROFINET diagnostics | Option 1 is correct; DCP is the Layer-2 PROFINET protocol used to assign device names. |
| ex22 | HMI basics | Option 1 is correct; 'Set bit while pressed' is the standard momentary action for jogging in WinCC/TIA Portal. |
| ex23 | HMI basics | Option 1 is correct; HMI alarm runtime continuously evaluates tag states globally regardless of active screen. |
| ex24 | Safety relays and E-stop | Option 1 is correct; dual-channel cross-monitored safety wiring provides fault tolerance and diagnostic coverage. |
| ex25 | Safety relays and E-stop | Unambiguously correct. Standard PLCs are not fail-safe/SIL-rated and cannot be the sole stopping mechanism. |
| ex26 | Motor protection | Unambiguously correct. Thermal overload relay NC contact is wired in series with the contactor coil. |
| ex27 | Star-delta starting | Unambiguously correct. Transition pause prevents phase-to-phase short circuits caused by arcing between star and delta contactors. |
| ex28 | Start-stop self-locking | Unambiguously correct. Motor running only while start button pressed indicates a failed or disconnected seal-in contact. |
| ex29 | Blinking signal oscillator | Unambiguously correct. Two cross-connected TON timers are the standard IEC 61131-3 pattern for a continuous blinker. |
| ex30 | First-out alarm indication | Unambiguously correct. First-out logic distinguishes the initiating alarm from subsequent cascade alarms. |
| ex31 | Level control with hysteresis | Option index 1 is unambiguously correct; explanation accurately describes the purpose of hysteresis/deadband in pump control to prevent short-cycling. |

## Dropped questions

- **ex15** (Edge detection) — verdict `fix`: In S7-1200 / TIA Portal, built-in IEC counter instructions (CTU/CTD) perform rising-edge detection internally on CU/CD inputs, so a plain NO contact already counts only once per button press. The premise is misleading for S7-1200 IEC counters, so the question was removed instead of reworded into the bank unreviewed.

## Sources

New questions were adapted as original multiple-choice items from the knowledge points of the author's 30-exercise S7-1200 ladder-logic workbook (jog + continuous control, forward/reverse interlocking, sequential start/stop, star-delta changeover timing, TOF fan run-on, counting/packaging, two-timer blinker, first-out alarms, water-tower level control) and extended with new topics: analog scaling and wire-break diagnostics, PID basics, PROFINET device-name diagnostics, HMI operation and alarms, and safety relays / E-stop design.
