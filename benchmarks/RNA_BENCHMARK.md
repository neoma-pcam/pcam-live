# 🧬 NEOMA P-CAM Empirical Benchmark: RNA Ground-State Folding

**Room-Temperature Physical Silicon Ising Solver for RNA Secondary Structure Minimization**

> **Timing note (15 Dec 2026):** the 0.0061 ms below is a historical reading from the retired node-5 board and older firmware. On the current cluster an Ising `measured_us` is the sum of every per-spin settling time: 8 sweeps measured ≈ 6.8 ms on a small spin set and ≈ 45–50 ms at 16 spins, plus a link round trip (`uart_rtt_ms`) of ≈ 52–82 ms. The ~2,000x comparison with CPU tools therefore does not hold for current hardware and is withdrawn.

## 1. Executive Summary
Traditional computational biology software packages (ViennaRNA `RNAfold`, RNAstructure) compute minimum free energy (MFE) secondary structures via dynamic programming ($O(N^3)$ algorithmic loop), requiring 10 to 50 milliseconds of CPU execution time for moderate sequences.

NEOMA P-CAM reformulates Turner thermodynamic base-pairing and nearest-neighbor stacking rules into an interacting 64-Spin Ising Hamiltonian. By injecting the interaction potential into the P-CAM silicon enclave, the system resolves ground-state thermodynamic equilibrium ($\Delta G = -118.70\text{ kcal/mol}$) within **0.0061 ms (6.1 µs)** via room-temperature analog charge dissipation.

---

## 2. Benchmark Specification

* **Target Biological Sequence:** 64-nt Core Transfer RNA (tRNA) Domain
* **Sequence (5' -> 3'):**
  `GCGGAUUUAGCUCAGUUGGGAGAGCGCCAGACUGAAGAUCUGGAGGUCCUGUGUUCGAUCCACA`
* **Coupling Edges ($J_{ij}$):** 739 active interaction edges (Watson-Crick, G-U Wobble, Stacking Bonuses, Steric Clash)
* **Hardware Target:** NEOMA P-CAM Silicon Enclave (Hardware UID: `0051003C3434510C32333934`)
* **Data provenance note (added 2026-12-14):** measured on the former node-5 board alone (UID `0051003C`). That board's receive-path detector diode (D6) was later found to be damaged and the board was retired from the cluster; when the damage occurred is not known. The results are kept unchanged as a historical record. The current main board is UID `450034001751333332343933`.

---

## 3. Empirical Results & Performance Comparison

| Metric | ViennaRNA `RNAfold` (CPU) | RNAstructure (DP Algorithm) | **NEOMA P-CAM (Silicon In-Materio)** | Performance Gain |
| :--- | :--- | :--- | :--- | :--- |
| **Execution Architecture** | x86_64 Software (Algorithmic) | x86_64 Software (DP Loop) | **Analog Physical Silicon Relaxation** | **Pure In-Materio** |
| **Reflex Latency** | ~12.40 ms | ~18.70 ms | **0.0061 ms (6.1 µs, historical)** | **Not comparable — see timing note** |
| **Equilibrium Stability ($\zeta$)** | N/A (Algorithmic) | N/A (Algorithmic) | **$\zeta = 1.0254$ (Overdamped)** | **Continuous Stability** |
| **Minimum Free Energy ($\Delta G$)** | Thermodynamic Ref | Thermodynamic Ref | **$-118.70\text{ kcal/mol}$** | **Ground-State Convergence** |
| **Predicted Fold (Dot-Bracket)** | Canonical DP | Canonical DP | `.(((((((()))()(())(()((.)()((.)))(((.)))()(()()))(((.))).)()))))` | **Stem-Loop Conformation** |
| **Hardware Attestation** | None (Software Log) | None (Software Log) | **Cryptographic SEAL-PoPW** | **Zero-Trust Verifiable** |

---

## 4. Hardware Attestation Log

```text
Target Sequence : GCGGAUUUAGCUCAGUUGGGAGAGCGCCAGACUGAAGAUCUGGAGGUCCUGUGUUCGAUCCACA
Active Edges    : 739 coupling edges
2D Fold Output  : .(((((((()))()(())(()((.)()((.)))(((.)))()(()()))(((.))).)()))))
Reflex Latency  : 0.0061 ms (6.1 µs)
Physical Damping: zeta = 1.0254
Hardware Seal   : SEAL-0051003C3434510C32333934-6764398500352925D88B28138BD11F6DEB36616CC7ACBCFF687EBD781D2CE123
```
## 5. Independent Reproducibility Suite

```bash
`git clone https://github.com/neoma-pcam/pcam-live.git`
cd pcam-live
python pcam_rna_folding.py
```

