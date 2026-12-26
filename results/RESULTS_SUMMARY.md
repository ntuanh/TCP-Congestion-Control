# Tổng hợp Kết quả Thực nghiệm & Đối chiếu Lý thuyết (Đề 10)

Tài liệu tổng hợp toàn bộ kết quả mô phỏng rời rạc theo sự kiện (discrete-event simulation) cho **Đề 10: TCP Congestion Control**, sử dụng 5 hạt giống ngẫu nhiên (`seeds = [42, 100, 200, 300, 400]`) cho mọi thí nghiệm có mất gói ngẫu nhiên.

---

## 1. Ba kịch bản chuẩn (`configs/scenario_*.yaml`)

| Kịch bản | Cấu hình | BDP (segments) | Link Util | Drops (Queue / Random) | Jain's Fairness |
|---|---|---:|---:|---|---:|
| **Light** | 1 flow, 10 Mbps, RTT 100 ms, Q=50, Loss 0%, 10 s | 85.6 | 90.9% | Q=1, R=0 | — |
| **Medium** | 2 flows, 10 Mbps, RTT 100 ms, Q=30, Loss 1%, 20 s | 85.6 | 25.1% | Q=1, R=43 | **0.9983** |
| **Heavy** | 4 flows, 10 Mbps, RTT 200 ms, Q=20, Loss 5%, 30 s | 171.2 | 9.7% | Q=0, R=155 | **0.9881** |

- **Scenario Light:** `Flow 0` đạt Throughput `9.087 Mbps`, Goodput `9.005 Mbps`, `avgRTT = 124.9 ms`, `Fast Retransmit = 1`, `Timeout = 0`.
- **Scenario Medium:** `Flow 0` (`1.204 Mbps`) và `Flow 1` (`1.308 Mbps`) chia sẻ băng thông cân bằng với `avgRTT ≈ 101.6 ms`.
- **Scenario Heavy:** Với RTT 200 ms và mất gói 5%, 4 luồng chỉ đạt `0.217 – 0.279 Mbps/luồng` (`22–26` Timeout/luồng).

---

## 2. Kiểm chứng Toán học: Simulation vs Mathis (1997) vs Padhye (1998)

Cấu hình: 1 luồng TCP Reno, Bandwidth = `50 Mbps` (chế độ loss-limited), Base RTT = `100 ms`, Queue = `200 packets`, `RTO_min = 0.2 s`, Duration = `30 s`, 5 seeds.

| Loss Rate $p$ | Sim Throughput (Mean ± Std, Mbps) | Mathis (1997) (Mbps) | Sai số Mathis | Padhye (1998) (Mbps) | Sai số Padhye | Mean Timeouts |
|---:|---:|---:|---:|---:|---:|---:|
| 0.001 | 4.630 ± 0.660 | 4.509 | 2.7% | 4.489 | 3.1% | 0.0 |
| 0.005 | 2.070 ± 0.124 | 2.016 | 2.7% | 1.972 | 5.0% | 0.6 |
| 0.010 | 1.302 ± 0.116 | 1.426 | 8.7% | 1.365 | 4.6% | 3.0 |
| 0.020 | 0.871 ± 0.090 | 1.008 | 13.7% | 0.924 | 5.8% | 7.8 |
| 0.050 | 0.491 ± 0.051 | 0.638 | **23.0%** | 0.513 | **4.4%** | 28.2 |
| 0.100 | 0.320 ± 0.048 | 0.451 | **29.0%** | 0.283 | **13.1%** | 44.6 |

**Phân tích:**
- Ở loss thấp ($p \le 0.005$), hầu như không xảy ra RTO Timeout (`0.0–0.6`), cả **Mathis** và **Padhye** đều dự đoán sát mô phỏng (sai số `2.7–5.0%`).
- Khi loss tăng lên $5\%\text{–}10\%$, số lần RTO Timeout tăng vọt (`28.2–44.6` lần). **Mathis (1997)** bỏ qua pha Timeout nên dự đoán quá cao (sai số lên tới `23–29%`), trong khi **Padhye (1998)** có tính thành phần $T_0$ nên bám sát thực nghiệm (`4.4%` ở $p=5\%$).

---

## 3. Khảo sát đủ 4 tham số Đề 10 (5 seeds / điểm)

1. **Bottleneck Bandwidth** (1 flow, Base RTT = `100 ms`, Q = `100`, 5 seeds):
   - **Không mất gói (`Loss = 0%`, Bandwidth-limited):** `5 Mbps` → `4.941 Mbps` (Util `98.8%`), `10 Mbps` → `9.489 Mbps` (`94.9%`), `20 Mbps` → `15.958 Mbps` (`79.8%`), `50 Mbps` → `18.057 Mbps` (`36.1%`, giới hạn bởi tốc độ mở cửa sổ tuyến tính trong 20s).
   - **Có mất gói (`Loss = 0.5%`, Loss-limited):** `5 Mbps` → `2.100 ± 0.185 Mbps`, `10 Mbps` → `2.138 ± 0.196 Mbps`, `20 Mbps` → `2.153 ± 0.202 Mbps`, `50 Mbps` → `2.162 ± 0.204 Mbps`.
   → Chứng minh rõ: khi không mất gói thông lượng tăng theo băng thông, còn khi có mất gói 0.5% luồng bị bão hòa bởi loss & RTT.
2. **Base RTT** (1 flow, BW = `10 Mbps`, Loss = `1%`, Q = `50`):
   - `20 ms` → `5.625 ± 0.332 Mbps`
   - `50 ms` → `2.460 ± 0.174 Mbps`
   - `100 ms` → `1.316 ± 0.150 Mbps`
   - `200 ms` → `0.629 ± 0.077 Mbps`
   → Khớp tỷ lệ nghịch $T \propto 1/\text{RTT}$.
3. **Packet Loss Rate** (1 flow, BW = `10 Mbps`, RTT = `100 ms`, Q = `50`):
   - `0.0%` → `9.341 Mbps` (Goodput `9.293 Mbps`)
   - `0.5%` → `2.138 ± 0.196 Mbps`
   - `1.0%` → `1.316 ± 0.150 Mbps`
   - `5.0%` → `0.474 ± 0.041 Mbps`
   - `10.0%` → `0.318 ± 0.060 Mbps`
4. **Số luồng đồng thời** (BW = `10 Mbps`, RTT = `100 ms`, Loss = `1%`, Q = `50`):
   - `1 flow` → Total `1.316 Mbps`, Per-flow `1.316 Mbps`, Fairness `1.0000`
   - `2 flows` → Total `2.583 Mbps`, Per-flow `1.292 Mbps`, Fairness `0.9828 ± 0.0125`
   - `4 flows` → Total `5.020 Mbps`, Per-flow `1.255 Mbps`, Fairness `0.9836 ± 0.0120`
   - `8 flows` → Total `9.019 Mbps`, Per-flow `1.127 Mbps`, Fairness `0.9823 ± 0.0122`

---

## 4. Độ công bằng & Hội tụ AIMD (`fairness_study.py`)

- **Staggered Join & Chiu–Jain AIMD Phase Plot:** Flow 0 bắt đầu tại $t = 0\text{ s}$ (chiếm gần trọn `10 Mbps`), Flow 1 vào tại $t = 5\text{ s}$. Quỹ đạo $(x_0(t), x_1(t))$ hội tụ dần dọc đường hiệu suất $x_0 + x_1 = 10\text{ Mbps}$ tiến về đường công bằng $x_0 = x_1 = 5\text{ Mbps}$ (`Jain's Fairness = 0.9142` tính cả giai đoạn 5s đầu chỉ có Flow 0).
- **RTT Unfairness (Flow 0 RTT = `40 ms` vs Flow 1 RTT = `160 ms`, 5 seeds, Loss = `0.5%`):**
  - `Flow 0`: `4.665 ± 0.265 Mbps`
  - `Flow 1`: `1.259 ± 0.309 Mbps`
  - Tỷ số $T_0 / T_1 = 3.87 \pm 0.86$ (số mũ thực nghiệm $\alpha = 1.01$, gần tỷ lệ $\text{RTT}_1 / \text{RTT}_0 = 4.0$), **Jain's Fairness giảm xuống `0.7496 ± 0.0528`**.
  → Chứng minh nhược điểm kinh điển của TCP Reno: luồng có RTT ngắn tăng cửa sổ nhanh hơn và chiếm băng thông áp đảo khi dùng chung bottleneck.

---

## 5. So sánh biến thể: TCP Tahoe vs Reno vs CUBIC (5 seeds)

| Kịch bản | TCP Tahoe (Mbps) | TCP Reno (Mbps) | TCP CUBIC (Mbps) | Nhận xét |
|---|---:|---:|---:|---|
| **High-BDP** (50M, 100ms, 0.1% loss) | 2.847 ± 0.475 | 4.686 ± 0.702 | **5.023 ± 0.821** | Tahoe tụt mạnh do reset `cwnd=1` khi 3 dup-ACK (`114` FR); CUBIC đạt cao nhất |
| **Moderate Loss** (10M, 100ms, 1% loss) | 0.970 ± 0.139 | **1.316 ± 0.150** | 1.299 ± 0.201 | Reno & CUBIC tương đương nhau trong vùng loss trung bình |
| **High Loss** (10M, 100ms, 5% loss) | 0.422 ± 0.026 | **0.474 ± 0.041** | 0.449 ± 0.033 | Timeout chi phối (`~10–20` TOs), các biến thể đều bị giới hạn nặng |
| **2-Flow Fairness** (10M, 100ms, 1% loss) | 1.903 (Jain 0.9920) | 2.583 (Jain 0.9828) | 2.539 (Jain **0.9951**) | Cả 3 giữ độ công bằng cao khi cùng RTT |

---

## 6. Giới hạn mô hình

1. **Single shared bottleneck & Drop-Tail FIFO:** chưa mô hình hóa mạng đa chặng (multi-hop) hoặc AQM (RED, CoDel).
2. **Ideal Receiver & Reverse Path:** ACK gửi ngay cho mỗi gói (chưa có Delayed ACK / SACK); chiều ACK chỉ chịu propagation delay.
3. **Mất gói Bernoulli i.i.d.:** mất gói ngẫu nhiên độc lập, chưa mô phỏng bursty loss (Gilbert–Elliott).
4. **Infinite Receiver Buffer mặc định:** `rwnd = ∞` trừ khi cấu hình tường minh để kiểm tra flow control.
