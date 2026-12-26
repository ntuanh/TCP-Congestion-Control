# Hướng dẫn Bài tập lớn (ET4230)

## I. Mục tiêu và phạm vi

Bài tập lớn giúp sinh viên chuyển các nguyên lý của mạng máy tính thành mô hình, chương trình hoặc hệ thống thử nghiệm có thể kiểm chứng; thiết kế kịch bản, đo lường hiệu năng và giải thích sự khác biệt giữa kết quả lý thuyết với thực nghiệm.

- Giải thích đúng cơ chế giao thức/thuật toán và giả định của mô hình; xác định các giới hạn của mô phỏng.
- Thiết kế thí nghiệm có biến độc lập, tham số kiểm soát, chỉ tiêu đo và lặp thử nghiệm phù hợp.
- Lập trình, kiểm thử, thu thập dữ liệu và trình bày kết quả bằng bảng, biểu đồ có đơn vị và nhận xét.
- Tổ chức làm việc nhóm, sử dụng công cụ hỗ trợ hợp lý, trình bày và bảo vệ phần việc cá nhân.

## II. Quy định chung

- Mỗi nhóm gồm 05 sinh viên. Mỗi nhóm thực hiện 01 đề; giảng viên phê duyệt đề, phạm vi và phân công trước khi triển khai.
- Có thể chọn Python/C++/Java và thư viện phù hợp; khuyến khích ns-3, OMNeT++, Mininet, Wireshark hoặc công cụ tương đương khi đúng bản chất bài toán. Không bắt buộc mọi đề dùng cùng một công cụ.
- Mô phỏng phải có mã nguồn hoặc cấu hình kịch bản tự xây dựng/điều chỉnh; không chấp nhận chỉ chạy demo có sẵn mà không phân tích cơ chế và đóng góp.
- Đối với đề lập trình socket, phải chạy thực tế với ít nhất hai tiến trình/máy ảo hoặc host khác nhau trên các máy khác nhau, có log hoặc gói tin chứng minh hoạt động.
- Mỗi đề có tối thiểu 03 kịch bản thử nghiệm, bao gồm tải nhẹ/trung bình/cao hoặc các điều kiện phù hợp; thay đổi tối thiểu 02 tham số có ý nghĩa. Với thí nghiệm ngẫu nhiên, nên thực hiện từ 05 lần chạy với hạt giống khác nhau và báo cáo trung bình/độ phân tán.
- Báo cáo phân biệt kết quả quan sát, nhận định suy ra và giới hạn; không diễn giải mô hình đơn giản như bằng chứng về hiệu năng mạng thực tế.
- Được sử dụng AI tạo sinh như công cụ hỗ trợ có khai báo; nhóm chịu trách nhiệm hiểu, kiểm thử, trích dẫn và bảo vệ mọi mã nguồn/kết quả. Cấm tạo dữ liệu hoặc kết quả giả.
- **Thời hạn:** Nộp bản mềm trước thời điểm kết thúc học kỳ 03 tuần; lịch cụ thể, kênh nộp và ngày bảo vệ do giảng viên thông báo. Nộp bản in khi bảo vệ nếu có yêu cầu.

**Quy ước đặt tên tệp nén:** `ET4230_HK[ky]_N[so-nhom]_D[so-de].zip` (ví dụ: `ET4230_HK1_N03_D07.zip`); thay `[ky]` bằng mã học kỳ thực tế do lớp công bố.

## III. Cấu trúc và sản phẩm bàn giao

- **01 báo cáo PDF** (khuyến nghị 15–25 trang, không tính phụ lục): mục tiêu; lý thuyết và tài liệu; mô hình/kiến trúc; thiết kế thí nghiệm; kết quả; phân tích; hạn chế; kết luận; tài liệu tham khảo.
- **Mã nguồn và dữ liệu:** Mã nguồn, file cấu hình/mô hình, bộ dữ liệu kết quả (CSV/JSON khi phù hợp), script tạo biểu đồ và `README.md` hướng dẫn môi trường, cài đặt, chạy lại, phiên bản công cụ.
- **Minh chứng và bảo vệ:** Video trình diễn 3–5 phút hoặc minh chứng tương đương (ảnh chụp, log, trace/pcap); slide bảo vệ ngắn gọn; bảng phân công và nhật ký đóng góp của 05 thành viên.
- **Yêu cầu số liệu:** Kết quả đo phải ghi rõ đơn vị, giá trị tham số, phiên bản/cấu hình thiết bị hoặc môi trường mô phỏng và cách tính chỉ tiêu.
- **Khuyến nghị cấu trúc thư mục:** `report/`, `src/`, `configs/`, `results/`, `plots/`, `demo/`, `README.md`; không đính kèm file build, máy ảo hoặc dữ liệu quá lớn nếu không cần.

## IV. Đề 10: TCP Congestion Control — Thay đổi cửa sổ và độ công bằng

- **Mục tiêu/triển khai:** Mô phỏng hoặc đo trong môi trường tái lập slow start, congestion avoidance, timeout/fast recovery theo biến thể TCP được chọn; xác định biến thể rõ ràng.
- **Tham số khảo sát:** Băng thông bottleneck; RTT; tỷ lệ mất gói; số luồng.
- **Chỉ tiêu đánh giá:** `cwnd` theo thời gian, throughput/goodput, RTT, fairness.
- **Yêu cầu riêng:** Không trộn quy tắc Reno/CUBIC/BBR nếu chưa định nghĩa; so sánh 1 và nhiều luồng.
