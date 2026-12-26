# Hướng dẫn Phân tích Gói tin TCP trên Wireshark

Tài liệu này hướng dẫn mở và phân tích các file `.pcap` thu được từ Mininet (`demo/traces/*.pcap`) để minh chứng cơ chế **Slow Start, Congestion Avoidance, 3 Dup-ACK Fast Retransmit, RTO Timeout** và **RTT Unfairness** khi viết báo cáo hoặc bảo vệ Đề 10.

## 1. Cài đặt và chạy thu trace

```bash
sudo apt update && sudo apt install -y mininet iperf3 tshark wireshark
sudo modprobe tcp_bbr  # tùy chọn nạp thêm BBR nếu kernel hỗ trợ

# Chạy các kịch bản Mininet và ghi .pcap vào demo/traces/
sudo python3 src/emulation/runner.py

# Đối chiếu 3 chiều (Python vs Mininet vs Lý thuyết) và vẽ biểu đồ
.venv/bin/python src/emulation/compare.py
```

Các file trace sinh ra trong `demo/traces/`:
- `light.pcap`: 1 luồng TCP Reno, 10 Mbps, RTT 100 ms, mất gói 0%, Drop-Tail 50 gói.
- `medium.pcap`: 2 luồng TCP Reno, 10 Mbps, RTT 100 ms, mất gói 1%, Drop-Tail 30 gói.
- `rtt_unfairness.pcap`: 2 luồng TCP Reno dùng chung bottleneck (RTT 40 ms vs 160 ms).
- `variant_high_bdp_<algo>.pcap` và `variant_loss1pct_<algo>.pcap`: đối chứng `reno`, `cubic`, `bbr`.

## 2. Display Filter chuẩn trên Wireshark

Mở file `.pcap` bằng `wireshark demo/traces/medium.pcap &` rồi lọc theo bảng sau:

| Mục tiêu kiểm chứng | Display Filter | Ý nghĩa quan sát |
|---|---|---|
| Tách từng luồng iperf3 | `tcp.port == 5201` | `5201` = Flow 0, `5202` = Flow 1 |
| Bắt Duplicate ACK | `tcp.analysis.duplicate_ack` | Xác nhận phía nhận gửi liên tiếp `Dup ACK #1, #2, #3` |
| Bắt Fast Retransmit | `tcp.analysis.fast_retransmission` | Phát lại ngay sau 3 Dup-ACK mà không chờ RTO |
| Bắt truyền lại do Timeout | `tcp.analysis.retransmission && !tcp.analysis.fast_retransmission` | Gói được gửi lại sau khoảng nghỉ RTO |
| Kiểm tra bắt tay & MSS/SACK | `tcp.flags.syn == 1` | Kiểm tra MSS (`1448`/`1460`), Window Scaling, SACK |

## 3. Xuất 3 đồ thị trong Wireshark

1. Chọn 1 gói dữ liệu thuộc luồng cần xem (ví dụ từ `10.0.0.1` đến `10.0.0.101`, cổng `5201`).
2. Vào **Statistics -> TCP Stream Graphs**:
   - **Time-Sequence (Stevens):** đường cong tăng mũ (Slow Start), tăng tuyến tính (Congestion Avoidance), và đoạn phẳng khi mất gói / Fast Retransmit.
   - **Round Trip Time:** với `light.pcap`, RTT giữ ổn định quanh `100 ms` rồi tăng tuyến tính do hàng đợi Drop-Tail tích gói trước khi tràn.
   - **Throughput:** dao động răng cưa (sawtooth) của AIMD quanh băng thông bottleneck.

## 4. Giải thích chênh lệch giữa Linux TCP và Mô phỏng Python / Lý thuyết

Khi đối chiếu trong `results/mininet/cross_validation.csv`, Linux kernel TCP thường khác mô phỏng Reno thuần (RFC 5681) do các cơ chế mặc định trên nhân Linux:
- **Initial Window = 10 segments (RFC 6928)** thay vì `IW1`.
- **SACK (RFC 2018) và PRR (RFC 6937)** giúp phục hồi nhiều gói mất trong cùng cửa sổ tốt hơn Reno thuần.
- **Delayed ACK (RFC 5681 §4.2)** gộp 1 ACK cho mỗi 2 phân đoạn (`b = 2`).
- **HyStart++ & Pacing** trong CUBIC/BBR giúp giảm burst tràn hàng đợi Drop-Tail.
