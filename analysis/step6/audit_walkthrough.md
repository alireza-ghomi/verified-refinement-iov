# Step-by-step evaluator for three vehicles

Frame L40_f10 of the authors' data, with the M0 allocation, the fading of the same frame (E_auth) and the offloading fractions from the authors' LP. All numbers were computed by `audit_manual.py`, a separate implementation with plain loops. They agree with our evaluator to 1e-15.

**Rules:**
- Rate of each link: `n·180kHz·log2(1+S/N)/2`.
  - S is the sum of the received power over the link's RBs, with full power on each RB.
  - N is the noise over all those RBs.
  - The division by 2 is because of the two slots.
- Transmission time = load ÷ rate.
- **Arrival** at the server = end of transmission.
- **Start** = max(arrival, end of the previous job in the FIFO queue).
- **Wait** = start − arrival.
- **Computation** = load × 1000 cycles ÷ frequency. The local frequency is 0.5 GHz, the UAV 5 GHz and the BS 9 GHz.
- **Delay** = maximum of the three branches. The **deadline** is 1 s.

## Vehicle 2 — local computation dominates

- **Load:** 1.0 Mbit. Local share 0.383, BS share 0.000, UAV share 0.617 (UAV number 4).
- **Local:** 0.383 Mbit × 1000 ÷ 0.5 GHz = **0.7657 s**.
- **BS:**
  - 1 RB, rate 1.1161 Mb/s.
  - Transmission 0.0000 s. Arrival 0.0000, start 0.0000, wait 0.0000.
  - Computation 0.0000 s. Total **0.0000 s**.
- **UAV:**
  - 1 RB, rate 1.4869 Mb/s.
  - Transmission 0.4151, wait 0.2128, computation 0.1234. Total **0.7513 s**.
- **Delay** = maximum = **0.7657 s**. Deadline 1 s: met.

## Vehicle 25 — queue dominates

- **Load:** 0.5 Mbit. Local share 0.371, BS share 0.000, UAV share 0.629 (UAV number 4).
- **Local:** 0.185 Mbit × 1000 ÷ 0.5 GHz = **0.3708 s**.
- **BS:**
  - 1 RB, rate 1.4746 Mb/s.
  - Transmission 0.0000 s. Arrival 0.0000, start 0.0000, wait 0.0000.
  - Computation 0.0000 s. Total **0.0000 s**.
- **UAV:**
  - 1 RB, rate 1.5817 Mb/s.
  - Transmission 0.1989, wait 0.3033, computation 0.0629. Total **0.5651 s**.
- **Delay** = maximum = **0.5651 s**. Deadline 1 s: met.

## Vehicle 0 — transmission dominates

- **Load:** 0.5 Mbit. Local share 0.389, BS share 0.000, UAV share 0.611 (UAV number 2).
- **Local:** 0.194 Mbit × 1000 ÷ 0.5 GHz = **0.3888 s**.
- **BS:**
  - 1 RB, rate 1.2234 Mb/s.
  - Transmission 0.0000 s. Arrival 0.0000, start 0.0000, wait 0.0000.
  - Computation 0.0000 s. Total **0.0000 s**.
- **UAV:**
  - 1 RB, rate 1.3969 Mb/s.
  - Transmission 0.2188, wait 0.1608, computation 0.0611. Total **0.4407 s**.
- **Delay** = maximum = **0.4407 s**. Deadline 1 s: met.

The same numbers are in `audit_walkthrough.csv`.
