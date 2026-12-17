# Paper tables (recomputed from the stored per-frame data)

| id | Method | Reference | Evaluator | Data | n | Difference (pp) | 95% CI | p (Holm) | Previous | Change > 0.1 |
|---|---|---|---|---|---|---|---|---|---|---|
| s2_M1 | M1 | M0 | E_auth (fresh) | authors | 100 | -0.88 | [-1.39, -0.35] | 0.0053 | -0.88 |  |
| s2_M5100 | M5_B100 | M0 | E_auth (fresh) | authors | 100 | +3.27 | [+2.82, +3.71] | 8.2e-13 | +3.27 |  |
| s2_M3100 | M3_B100 | M0 | E_auth (fresh) | authors | 100 | +2.07 | [+1.75, +2.41] | 4.8e-11 | +2.07 |  |
| s2_M5B100_stale | M5_B100 stale | M0 | E_auth (stale fading) | authors | 95 | +0.48 | [+0.11, +0.87] | 0.23 | +0.48 |  |
| s3_A1 | M5_B30 | M0 | E_erg (LS) | authors | 100 | +2.05 | [+1.64, +2.47] | 2.2e-10 | +2.05 |  |
| s3_A1_K20000 | M5_B30 | M0 | K20000 (LS) | authors | 100 | +1.48 | [+1.11, +1.86] | 6.8e-08 |  |  |
| s3_A2 | M1 | M0 | E_erg (LS) | authors | 100 | -0.88 | [-1.33, -0.41] | 0.003 | -0.88 |  |
| s3_fresh_M5 | M5_B30 fresh | M0 | E_auth (fresh) | authors | 100 | +2.63 | [+2.28, +3.00] | 4.1e-12 |  |  |
| s3_fresh_M5_on_erg | M5_B30 fresh | M0 | E_erg | authors | 100 | +0.55 | [+0.23, +0.89] | 0.011 |  |  |
| s4_A1_E_erg | O3 | O0 | E_erg (LS) | authors | 100 | +3.91 | [+3.55, +4.29] | 6.5e-15 | +3.91 |  |
| s4_A1_K20000 | O3 | O0 | K20000 (LS) | authors | 100 | +3.91 | [+3.54, +4.28] | 6.5e-15 |  |  |
| s4_A2_E_erg | O3 | M5_B30 | E_erg (LS) | authors | 100 | +1.86 | [+1.58, +2.14] | 1.3e-08 | +1.86 |  |
| s4_A2_K20000 | O3 | M5_B30 | K20000 (LS) | authors | 100 | +1.86 | [+1.58, +2.15] | 1.5e-08 |  |  |
| s4_A3k2_E_erg | O3+removal-only|k2 | O3 | E_erg (LS) | authors | 100 | +0.30 | [+0.01, +0.57] | 0.97 | +0.30 |  |
| s4_A3k2_K20000 | O3+removal-only|k2 | O3 | K20000 (LS) | authors | 100 | +0.30 | [+0.00, +0.57] | 0.97 |  |  |
| s4_A3k4_E_erg | O3+removal-only|k4 | O3 | E_erg (LS) | authors | 100 | +0.27 | [-0.01, +0.54] | 0.97 | +0.27 |  |
| s4_A3k4_K20000 | O3+removal-only|k4 | O3 | K20000 (LS) | authors | 100 | +0.22 | [-0.08, +0.52] | 0.97 |  |  |
| s4_A4_E_erg | M5O3_B30 | O3 | E_erg (LS) | authors | 100 | +1.52 | [+1.25, +1.81] | 2.8e-09 | +1.52 |  |
| s4_A4_K20000 | M5O3_B30 | O3 | K20000 (LS) | authors | 100 | +1.43 | [+1.12, +1.77] | 1.5e-08 |  |  |
| s4_M0removal_k4_E_erg | M0+removal-only|k4 | O0 | E_erg (LS) | authors | 100 | +2.80 | [+2.41, +3.19] | 3.5e-12 |  |  |
| s4_M0removal_k4_K20000 | M0+removal-only|k4 | O0 | K20000 (LS) | authors | 100 | +2.82 | [+2.44, +3.22] | 3.5e-12 |  |  |
| s4_M5O3_vs_O0_E_erg | M5O3_B30 | O0 | E_erg (LS) | authors | 100 | +5.43 | [+4.97, +5.89] | 4.9e-16 |  |  |
| s4_M5O3_vs_O0_K20000 | M5O3_B30 | O0 | K20000 (LS) | authors | 100 | +5.34 | [+4.90, +5.77] | 4.3e-16 |  |  |
| s4_R1 | R1 | see step4_summary | E_erg (LS) | simulator, 10 seeds | 10 | +2.44 | [+2.24, +2.63] | 0.0068 | +2.44 |  |
| s4_R2 | R2 | see step4_summary | E_erg (LS) | simulator, 10 seeds | 10 | +1.24 | [+1.01, +1.47] | 0.0068 | +1.24 |  |
| s4_R3 | R3 | see step4_summary | E_erg (LS) | simulator, 10 seeds | 10 | +4.47 | [+4.10, +4.83] | 0.0068 | +4.47 |  |
| s4_R4 | R4 | see step4_summary | E_erg (LS) | simulator, 10 seeds | 10 | -1.41 | [-1.76, -1.05] | 1 | -1.41 |  |
| s4_R5a | R5a | see step4_summary | E_erg (LS) | simulator, 10 seeds | 10 | +5.63 | [+5.32, +5.94] | 0.0068 | +5.63 |  |
| s4_R5b | R5b | see step4_summary | E_erg (LS) | simulator, 10 seeds | 10 | +1.16 | [+0.92, +1.40] |  | +1.16 |  |
| s4_R6 | R6 | see step4_summary | E_erg (LS) | simulator, 10 seeds | 10 | +9.16 | [+8.66, +9.67] | 0.0068 | +9.16 |  |
| s4_R7 | R7 | see step4_summary | E_erg (LS) | simulator, 10 seeds | 10 | +7.09 | [+6.49, +7.69] | 0.0068 | +7.09 |  |
| s5_5A1 | 5A1 | see plan | K20000 (LS) | authors | 100 | -0.86 | [-1.06, -0.66] | 1 |  |  |
| s5_5A2 | 5A2 | see plan | K20000 (LS) | authors | 100 | +0.92 | [+0.71, +1.15] | 8.2e-08 |  |  |
| s5_5A3 | 5A3 | see plan | K20000 (LS) | authors | 100 | +4.79 | [+4.38, +5.21] | 1.2e-16 |  |  |
| s5_5B1 | O3_eps0 | O0 | K20000 (LS) | authors | 100 | +2.82 | [+2.29, +3.34] | 3.8e-14 |  |  |
| s5_E_M5O3_B30@1s | M5O3_B30@1s | O0 | K20000 (LS) | simulator, 10 seeds | 10 | +10.06 | [+9.58, +10.54] | 0.0029 |  |  |
| s5_E_O3_B25 | O3_B25 | O0 | K20000 (LS) | simulator, 10 seeds | 10 | +5.09 | [+4.78, +5.40] | 0.0029 |  |  |
| s5_E_O3_eps0 | O3_eps0 | O0 | K20000 (LS) | simulator, 10 seeds | 10 | +1.70 | [+1.52, +1.89] | 0.0029 |  |  |

## ω3 = 20 sensitivity (independent evaluator, step 5 Part A; success does not change)

| Method | J (ω3=5) | Rank | J (ω3=20) | Rank |
|---|---|---|---|---|
| M5O3_B30 | 29.92 | 1 | 34.83 | 1 |
| M5O3e_B30_off200 | 30.17 | 2 | 35.67 | 2 |
| M5O3e_B10_off200 | 30.26 | 3 | 36.12 | 3 |
| M5O3e_B5_off200 | 30.31 | 4 | 36.31 | 4 |
| O3_B200 | 30.41 | 5 | 36.83 | 5 |
| O3_B100 | 31.10 | 6 | 37.59 | 6 |
| M5O3e_B30_off50 | 31.39 | 7 | 37.84 | 7 |
| M5O3e_B10_off50 | 31.53 | 8 | 38.37 | 8 |
| M5O3e_B5_off50 | 31.57 | 9 | 38.55 | 9 |
| O3_B50 | 31.64 | 10 | 38.91 | 10 |
| O3_B25 | 32.38 | 11 | 41.26 | 11 |
| O0 | 35.70 | 12 | 50.46 | 12 |

## Step 5b — real LLM (model: qwen/qwen3-235b-a22b-2507 via OpenRouter (DeepInfra) — not the paper's qwen3-235b-a22b (deprecated on OpenRouter, 9 Oct 2026))

| id | Comparison | Evaluator | n | Difference (pp) | 95% CI | p (Holm for D1/D2) | Verdict |
|---|---|---|---|---|---|---|---|
| s5b_D1_K20000 | D1 | K20000 (LS) | 100 | +0.05 | [-0.18, +0.28] | 0.0026 | confirmed |
| s5b_D2_K20000 | D2 | K20000 (LS) | 100 | +0.20 | [-0.09, +0.49] | 0.17 | inconclusive |
| s5b_L1-C1_K20000 | L1-C1 | K20000 (LS) | 100 | +0.05 | [-0.18, +0.27] |  |  |
| s5b_L1-M3_K20000 | L1-M3 | K20000 (LS) | 100 | -0.08 | [-0.40, +0.23] |  |  |
| s5b_L0-O0_K20000 | L0-O0 | K20000 (LS) | 100 | -0.60 | [-0.99, -0.19] |  |  |
| s5b_L1-O0_K20000 | L1-O0 | K20000 (LS) | 100 | +4.19 | [+3.72, +4.63] |  |  |
| s5b_D1_E_erg | D1 | E_erg (LS) | 100 | +0.15 | [-0.02, +0.32] | 0.00019 | confirmed |
| s5b_D2_E_erg | D2 | E_erg (LS) | 100 | +0.31 | [+0.05, +0.58] | 0.071 | inconclusive |
| s5b_L1-C1_E_erg | L1-C1 | E_erg (LS) | 100 | +0.15 | [-0.03, +0.32] |  |  |
| s5b_L1-M3_E_erg | L1-M3 | E_erg (LS) | 100 | +0.03 | [-0.21, +0.28] |  |  |
| s5b_L0-O0_E_erg | L0-O0 | E_erg (LS) | 100 | -0.69 | [-1.12, -0.25] |  |  |
| s5b_L1-O0_E_erg | L1-O0 | E_erg (LS) | 100 | +4.28 | [+3.82, +4.72] |  |  |

## Step 6

| id | Comparison | Data | n | Difference (pp) | 95% CI | Holm | Verdict |
|---|---|---|---|---|---|---|---|
| s6_6A1 | 6A1 | authors | 100 | +3.89 | [+3.51, +4.29] | 2.7e-16 | confirmed |
| s6_6A2 | 6A2 | authors | 100 | +29.10 | [+28.04, +30.14] | 5.8e-18 | confirmed |
| s6_6A3 | 6A3 | authors | 100 | +4.76 | [+4.35, +5.19] | 1.2e-16 | confirmed |
| s6_B1 | B1 | authors | 100 | -0.14 | [-0.39, +0.12] | 0.69 | rejected |
| s6_O3-O0 | O3-O0 | authors | 100 | +3.87 | [+3.51, +4.25] |  |  |
| s6_O3+-O0 | O3+-O0 | authors | 100 | +3.73 | [+3.35, +4.11] |  |  |
| s6_B1-O0 | B1-O0 | authors | 100 | -0.02 | [-0.06, +0.00] |  |  |
| s6_B2-O0 | B2-O0 | authors | 100 | -25.23 | [-26.26, -24.22] |  |  |
| s6_M5O3@1s-O0 | M5O3@1s-O0 | authors | 100 | +4.74 | [+4.33, +5.16] |  |  |
| s6_M5O3+@1s-O0 | M5O3+@1s-O0 | authors | 100 | +4.46 | [+4.05, +4.89] |  |  |
| s6_M5O3+@1s-M5O3@1s | M5O3+@1s-M5O3@1s | authors | 100 | -0.28 | [-0.57, +0.02] |  |  |
| s6_B1-O3+ | B1-O3+ | authors | 100 | -3.75 | [-4.13, -3.38] |  |  |
| s6_B2-O3+ | B2-O3+ | authors | 100 | -28.96 | [-29.94, -28.00] |  |  |
| s6_sim_A1 | A1 | simulator, 10 seeds | 10 | +9.04 | [+8.55, +9.53] | 0.0029 |  |
| s6_sim_A2 | A2 | simulator, 10 seeds | 10 | +20.96 | [+20.31, +21.60] | 0.0029 |  |
| s6_sim_B1 | B1 | simulator, 10 seeds | 10 | +0.99 | [+0.76, +1.23] |  |  |
| s6_sim_O3_O0 | O3_O0 | simulator, 10 seeds | 10 | +9.05 | [+8.54, +9.56] |  |  |
| s6_sim_O3p_O0 | O3p_O0 | simulator, 10 seeds | 10 | +10.04 | [+9.49, +10.59] |  |  |
| s6_sim_B1_O0 | B1_O0 | simulator, 10 seeds | 10 | +0.01 | [-0.02, +0.04] |  |  |
| s6_sim_B2_O0 | B2_O0 | simulator, 10 seeds | 10 | -11.91 | [-12.83, -10.99] |  |  |
| s6_sim_M5_O0 | M5_O0 | simulator, 10 seeds | 10 | +10.07 | [+9.57, +10.56] |  |  |
| s6_sim_M5p_M5 | M5p_M5 | simulator, 10 seeds | 10 | +1.14 | [+0.84, +1.44] |  |  |
| s6_sim_A3 | A3 | simulator, 10 seeds | 10 | +10.06 | [+9.58, +10.54] | 0.0029 |  |

## Step 6b

| id | Comparison | Data | n | Difference (pp) | 95% CI | Holm | Verdict |
|---|---|---|---|---|---|---|---|
| s6b_6bA | 6bA | authors | 100 | +3.86 | [+3.48, +4.28] | 1.6e-15 | confirmed |
| s6b_6bB | 6bB | authors | 100 | -1.61 | [-1.97, -1.27] | 1 | rejected |
| s6b_6bC | 6bC | authors | 100 | +2.08 | [+1.77, +2.39] | 3.6e-10 | confirmed |
| s6b_6bD | 6bD | authors | 100 | -0.71 | [-1.00, -0.44] | 1 | rejected |
| s6b_O1-O0 | O1-O0 | authors | 100 | +0.25 | [-0.14, +0.65] |  |  |
| s6b_O2-O0 | O2-O0 | authors | 100 | +1.62 | [+1.27, +1.95] |  |  |
| s6b_O3-O0 | O3-O0 | authors | 100 | +3.87 | [+3.52, +4.25] |  |  |
| s6b_B1'-O0 | B1'-O0 | authors | 100 | +0.00 | [-0.07, +0.08] |  |  |
| s6b_B2'-O0 | B2'-O0 | authors | 100 | +5.48 | [+5.06, +5.90] |  |  |
| s6b_B2'-0.2-O0 | B2'-0.2-O0 | authors | 100 | +4.78 | [+4.34, +5.24] |  |  |
| s6b_B2 (naive)-O0 | B2 (naive)-O0 | authors | 100 | -25.23 | [-26.25, -24.22] |  |  |
| s6b_M5O3@1s-O0 | M5O3@1s-O0 | authors | 100 | +4.79 | [+4.37, +5.20] |  |  |
| s6b_sim_6bA | 6bA | simulator, 10 seeds | 10 | +9.03 | [+8.53, +9.53] | 0.0039 |  |
| s6b_sim_6bB | 6bB | simulator, 10 seeds | 10 | -2.72 | [-3.01, -2.42] | 1 |  |
| s6b_sim_6bC | 6bC | simulator, 10 seeds | 10 | +5.56 | [+5.25, +5.87] | 0.0039 |  |
| s6b_sim_6bD | 6bD | simulator, 10 seeds | 10 | -1.69 | [-2.01, -1.38] | 1 |  |

## Step 6c — three repeats of L0 and L1 (the same 100 authors' frames, all three repeats complete on 100 frames)

| id | Comparison | Evaluator | Part | n | Difference (pp) | 95% CI | p (two-sided, descriptive) | Note |
|---|---|---|---|---|---|---|---|---|
| s6c_L0-O0_rep1_K20000 | L0-O0 | K20000 (LS) | repeat 1 | 100 | -0.60 | [-0.99, -0.19] | 0.02 | repeat 1 = step 5b |
| s6c_L1-C1_rep1_K20000 | L1-C1 | K20000 (LS) | repeat 1 | 100 | +0.05 | [-0.18, +0.27] | 0.45 | repeat 1 = step 5b |
| s6c_L0-O0_rep2_K20000 | L0-O0 | K20000 (LS) | repeat 2 | 100 | -0.85 | [-1.30, -0.37] | 0.0014 |  |
| s6c_L1-C1_rep2_K20000 | L1-C1 | K20000 (LS) | repeat 2 | 100 | +0.17 | [-0.07, +0.42] | 0.07 |  |
| s6c_L0-O0_rep3_K20000 | L0-O0 | K20000 (LS) | repeat 3 | 100 | -0.65 | [-1.07, -0.21] | 0.0052 |  |
| s6c_L1-C1_rep3_K20000 | L1-C1 | K20000 (LS) | repeat 3 | 100 | +0.04 | [-0.16, +0.24] | 0.44 |  |
| s6c_L0-O0_pooled_K20000 | L0-O0 | K20000 (LS) | pooled 3 repeats | 100 | -0.70 | [-1.08, -0.30] | 0.0016 | all 100 frames available in all 3 repeats |
| s6c_L1-C1_pooled_K20000 | L1-C1 | K20000 (LS) | pooled 3 repeats | 100 | +0.09 | [-0.07, +0.25] | 0.17 | all 100 frames available in all 3 repeats |
| s6c_L0-O0_rep1_E_erg | L0-O0 | E_erg (LS) | repeat 1 | 100 | -0.69 | [-1.12, -0.25] | 0.0074 | repeat 1 = step 5b |
| s6c_L1-C1_rep1_E_erg | L1-C1 | E_erg (LS) | repeat 1 | 100 | +0.15 | [-0.03, +0.32] | 0.13 | repeat 1 = step 5b |
| s6c_L0-O0_rep2_E_erg | L0-O0 | E_erg (LS) | repeat 2 | 100 | -0.92 | [-1.41, -0.41] | 0.00075 |  |
| s6c_L1-C1_rep2_E_erg | L1-C1 | E_erg (LS) | repeat 2 | 100 | +0.20 | [-0.00, +0.42] | 0.073 |  |
| s6c_L0-O0_rep3_E_erg | L0-O0 | E_erg (LS) | repeat 3 | 100 | -0.72 | [-1.17, -0.25] | 0.0036 |  |
| s6c_L1-C1_rep3_E_erg | L1-C1 | E_erg (LS) | repeat 3 | 100 | +0.05 | [-0.12, +0.23] | 0.43 |  |
| s6c_L0-O0_pooled_E_erg | L0-O0 | E_erg (LS) | pooled 3 repeats | 100 | -0.78 | [-1.20, -0.34] | 0.00089 | all 100 frames available in all 3 repeats |
| s6c_L1-C1_pooled_E_erg | L1-C1 | E_erg (LS) | pooled 3 repeats | 100 | +0.13 | [+0.00, +0.28] | 0.055 | all 100 frames available in all 3 repeats |

## Step 7 — structured versus generic search (same evaluator, acceptance rule, start from O0 and budget of 200)

SA was tuned on the training seeds 100 to 107: T0=0.1, ratio=0.1, on 800 slots. Headline evaluator K20000 with a fixed decision. 5 repeats for the stochastic methods.

| Method | Frames: success % | J | Simulator: success % | J | Median/95th percentile time (frames) |
|---|---|---|---|---|---|
| O0 | 90.65 | 35.70 | 80.24 | 42.56 | 0.011 / 0.013 |
| R-off | 94.47 | 31.90 | 86.51 | 35.66 | 0.077 / 0.087 |
| SA | 94.44 | 32.34 | 86.62 | 36.03 | 0.079 / 0.089 |
| O3-from-O0 | 94.77 | 31.07 | 88.51 | 30.92 | 0.083 / 0.089 |

| id | Comparison | Data | n | Difference (pp) | 95% CI | p (Holm for H-7A..E) | Verdict |
|---|---|---|---|---|---|---|---|
| s7_7A_auth | R-off > O0 | authors | 100 | +3.83 | [+3.29, +4.41] | 6.5e-17 | confirmed |
| s7_7B_auth | SA > O0 | authors | 100 | +3.79 | [+3.25, +4.36] | 8.1e-17 | confirmed |
| s7_7C_auth | O3-from-O0 >= R-off - 0.2 | authors | 100 | +0.29 | [-0.28, +0.88] | 0.022 | inconclusive |
| s7_7D_auth | O3-from-O0 >= SA - 0.2 | authors | 100 | +0.33 | [-0.23, +0.94] | 0.021 | inconclusive |
| s7_7E_auth | SA >= R-off - 0.2 | authors | 100 | -0.04 | [-0.16, +0.09] | 0.022 | confirmed |
| s7_O3-from-O0-O0_auth | O3-from-O0 - O0 | authors | 100 | +4.12 | [+3.71, +4.56] |  | descriptive |
| s7_SA-R-off_auth | SA - R-off | authors | 100 | -0.04 | [-0.16, +0.09] |  | descriptive |
| s7_O3-from-O0-R-off_auth | O3-from-O0 - R-off | authors | 100 | +0.29 | [-0.28, +0.88] |  | descriptive |
| s7_O3-from-O0-SA_auth | O3-from-O0 - SA | authors | 100 | +0.33 | [-0.23, +0.94] |  | descriptive |
| s7_7A_sim | R-off > O0 | simulator, 10 seeds | 10 | +6.26 | [+6.01, +6.51] | 0.0049 | confirmed |
| s7_7B_sim | SA > O0 | simulator, 10 seeds | 10 | +6.37 | [+6.11, +6.64] | 0.0049 | confirmed |
| s7_7C_sim | O3-from-O0 >= R-off - 0.2 | simulator, 10 seeds | 10 | +2.00 | [+1.77, +2.24] | 0.0049 | confirmed |
| s7_7D_sim | O3-from-O0 >= SA - 0.2 | simulator, 10 seeds | 10 | +1.89 | [+1.68, +2.11] | 0.0049 | confirmed |
| s7_7E_sim | SA >= R-off - 0.2 | simulator, 10 seeds | 10 | +0.11 | [+0.03, +0.19] | 0.0049 | confirmed |
| s7_O3-from-O0-O0_sim | O3-from-O0 - O0 | simulator, 10 seeds | 10 | +8.27 | [+7.86, +8.67] |  | descriptive |
| s7_SA-R-off_sim | SA - R-off | simulator, 10 seeds | 10 | +0.11 | [+0.03, +0.19] |  | descriptive |
| s7_O3-from-O0-R-off_sim | O3-from-O0 - R-off | simulator, 10 seeds | 10 | +2.00 | [+1.77, +2.24] |  | descriptive |
| s7_O3-from-O0-SA_sim | O3-from-O0 - SA | simulator, 10 seeds | 10 | +1.89 | [+1.68, +2.11] |  | descriptive |

### Success by load (K20000)

| Data | Method | L30 | L35 | L40 | L45 | L50 |
|---|---|---|---|---|---|---|
| Frames | O0 | 97.17 | 94.84 | 92.13 | 87.41 | 81.68 |
| Frames | R-off | 99.10 | 98.47 | 96.12 | 91.83 | 86.84 |
| Frames | SA | 99.18 | 98.42 | 96.14 | 91.81 | 86.63 |
| Frames | O3-from-O0 | 99.19 | 97.94 | 95.96 | 92.92 | 87.81 |
| Simulator | O0 | 94.57 | 90.61 | 85.38 | 71.03 | 59.63 |
| Simulator | R-off | 97.31 | 93.72 | 89.79 | 80.41 | 71.29 |
| Simulator | SA | 97.28 | 93.65 | 89.67 | 80.71 | 71.78 |
| Simulator | O3-from-O0 | 97.45 | 94.13 | 90.72 | 84.68 | 75.57 |

### Sensitivity to the bootstrap block size (frames, on these rows only)

| Block | R-off − O0 | SA − O0 | O3 − R-off |
|---|---|---|---|
| 3 | +3.83 [+3.33, +4.34] | +3.79 [+3.27, +4.29] | +0.29 [-0.20, +0.83] |
| 5 | +3.83 [+3.29, +4.41] | +3.79 [+3.25, +4.36] | +0.29 [-0.28, +0.88] |
| 10 | +3.83 [+3.34, +4.32] | +3.79 [+3.30, +4.27] | +0.29 [-0.25, +0.84] |
