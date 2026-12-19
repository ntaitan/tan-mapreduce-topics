# So sánh Random và K-means++ trên Hadoop

Mục tiêu là đo ảnh hưởng của khởi tạo tâm lên chất lượng và chi phí K-means Euclid. Cả hai lần chạy dùng cùng tệp /tan65/datasets/main20k/vectors.tsv trên HDFS. Giữ K = 8, số chiều = 64, tol = 0,001 và tối đa 15 vòng. Hai cách khởi tạo dùng cùng seed và cùng điểm đầu tiên. Dữ liệu từ cộng đồng Stack Overflow, [StackSample](https://www.kaggle.com/datasets/stackoverflow/stacksample) theo [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Không đọc Tags.csv.

## Lệnh PowerShell

Mở Docker Desktop và chạy tại thư mục gốc của dự án. Không cần build lại image.

```powershell
Set-Location D:\Tan-MR-CaNhan
docker compose up -d --wait --wait-timeout 240
docker compose exec -T node python -m unittest discover -s tests -p "test_compare.py" -v
docker compose exec -T node python -u -m src.experiments.compare pilot
docker compose exec -T node python -u -m src.experiments.compare run
```

Lệnh pilot kiểm tra các tệp có sẵn của pilot-plus65. Nếu lần trước dùng tên khác, thêm --pilot-name kèm tên thư mục. Chỉ lệnh run có thể nộp job huấn luyện. Chương trình chạy tuần tự main-random65 rồi main-plus65, tối đa 16 job YARN cho mỗi phương pháp gồm 15 job cập nhật và 1 job gán nhãn. Mỗi lần có thể dừng sớm. Giữ máy thức và tránh chạy ứng dụng nặng khác. Có thể xem tiến độ trên [YARN](http://localhost:8088/cluster/apps). Chụp tên ứng dụng, ID và trạng thái của cả hai lần chạy. Chụp các thư mục tâm và labels tại [NameNode](http://localhost:9870) trong /tan65/runs.

## Đọc kết quả

```powershell
Get-Content .\evidence\seed65\summary.json
Import-Csv .\evidence\seed65\comparison.csv | Format-Table init,n,iterations,stop_reason,final_sse,loop_seconds -AutoSize
Import-Csv .\evidence\seed65\history.csv | Format-Table name,iteration,sse_before_update,max_shift,map_input_records,map_output_records -AutoSize
```

- summary.json ghi chênh lệch SSE = SSE Random trừ SSE K-means++. Tỷ lệ giảm lấy chênh lệch chia cho SSE Random rồi nhân 100. Số dương nghĩa là K-means++ có SSE nhỏ hơn. Số âm nghĩa là Random có SSE nhỏ hơn. Nếu mẫu số bằng 0, tỷ lệ để trống.
- comparison.csv ghi tổng SSE sau khi gán lại nhãn theo tâm cuối. Tổng kích thước các cụm phải bằng n. loop_seconds gồm vòng cập nhật và lưu tâm, không gồm khởi tạo hoặc gán nhãn cuối. loop_and_assignment_seconds bao gồm gán nhãn và kiểm tra cuối, không gồm init_seconds.
- history.csv ghi SSE trước từng lần cập nhật. Muốn vẽ diễn biến đầy đủ, bổ sung điểm cuối từ final_sse. Dừng vì max_iter chỉ có nghĩa đạt giới hạn. Nếu một trong hai chưa hội tụ, mô tả kết quả trong giới hạn 15 vòng. Không báo cáo đã hội tụ cho cả hai.
- record_reduction_pct đo mức giảm số bản ghi bằng 100 × (1 − Map output records / Map input records). Đây là so sánh với phương án phát từng điểm, không phải số đo băng thông hay thời gian tiết kiệm. Trường bộ đếm trống nghĩa là không tìm thấy trong log.
- Trước khi kết luận chất lượng cụm, cần kiểm tra Silhouette, từ khóa, phân bố nhãn và hậu kiểm bằng thẻ ở giai đoạn tiếp theo. Một seed chỉ mô tả một cặp kết quả và thứ tự chạy có thể ảnh hưởng thời gian.

## Kiểm tra lại hoặc xử lý lỗi

Lệnh sau chỉ đọc bằng chứng và dữ liệu cục bộ, không nộp job Hadoop. Chương trình không ghi đè báo cáo khác đã có.

```powershell
docker compose exec -T node python -u -m src.experiments.compare report
```

Nếu ngắt giữa chừng, xem log cuối của thư mục runs tương ứng. Lần chạy hoàn tất sẽ được kiểm tra và tái sử dụng khi chạy lại run, kể cả khi phương pháp thứ hai thất bại. Nếu thư mục dở dang đã tồn tại, dùng tên mới cho riêng phương pháp gặp lỗi. Giữ nguyên các thư mục cũ để tra cứu.

```powershell
docker compose exec -T node python -u -m src.experiments.compare run --plus-name main-plus65-v2
```

Tương tự có thể dùng --random-name main-random65-v2. Sử dụng đúng tên đó trong lệnh report và các bước sau. Nếu cần kiểm tra độ ổn định, có thể chạy thêm từng cặp với --seed 66 và --seed 67. Seed này chỉ thay đổi bước khởi tạo, giữ nguyên mẫu và vector. Kết quả xuất vào evidence/seed66 và evidence/seed67. Tách riêng báo cáo từng seed.

Lưu ngoài Git các thư mục runs và data/processed, vì bước sau cần nhãn, vector và từ vựng. Git chỉ cần mã nguồn, kiểm thử, tài liệu và ba tệp thống kê tổng hợp đã kiểm tra.
