# Đánh giá hai cách khởi tạo K-means

Dữ liệu do cộng đồng Stack Overflow đóng góp, lấy từ [StackSample trên Kaggle](https://www.kaggle.com/datasets/stackoverflow/stacksample) theo [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Các thẻ chỉ được đọc sau khi kiểm tra nhãn và tâm cuối của cả hai lần chạy.

## 1. Chạy lại đánh giá trên máy đã hoàn thành commit 18

Thư mục làm việc là D:\Tan-MR-CaNhan. Cần giữ data/processed/main20k/ready, runs/main-random65, runs/main-plus65 và evidence/seed65. Git đã bỏ qua dữ liệu và thư mục runs nên cần sao lưu nếu chuyển máy. Chuẩn bị data/raw/Tags.csv có cột Id và Tag. Nếu Docker Desktop đang tắt, mở ứng dụng và đợi Engine running.

Các lệnh dưới đây dùng Python trong image có sẵn. Chúng bỏ qua boot.sh và không cần khởi động cụm Hadoop hoặc chạy lại các vòng huấn luyện.

```powershell
Set-Location D:\Tan-MR-CaNhan
Get-Item .\data\raw\Tags.csv, .\runs\main-random65\labels.tsv, .\runs\main-plus65\labels.tsv
docker compose run --rm --no-deps -T node python -m unittest discover -s tests -p "test_*.py" -v
docker compose run --rm --no-deps -T node python -u -m src.evaluation.evaluate
```

Nếu node đã chạy, có thể thay docker compose run --rm --no-deps -T node bằng docker compose exec -T node. Chương trình đọc các tệp được gắn tại /study. Nó sẽ dừng khi phát hiện sai ID, SHA-256, nhãn, SSE, kết quả YARN đã lưu hoặc thông số không đồng nhất. Không ghi đè thư mục đánh giá cũ. Để chạy lại, thêm --out evidence/seed65/evaluation-v2. Không dùng lại kết quả tổng hợp của một seed cho seed khác.

## 2. Đọc kết quả trong evidence/seed65/evaluation

| Tệp | Cách đọc |
|---|---|
| metrics.csv | Mỗi lần chạy một hàng. Silhouette dùng toàn bộ vector 64 chiều, khoảng cách Euclid. negative_silhouette_pct là tỷ lệ câu có Silhouette âm. |
| summary.json | Kích thước tập đối chiếu, số câu có thẻ, ARI và AMI giữa hai phân hoạch trên toàn bộ ID, tỷ lệ trùng sau khi ghép cụm, phương sai PCA. |
| profiles.csv | Mỗi phương pháp có 8 hàng. Gồm số câu, tỷ trọng, Silhouette theo cụm, 10 từ/cụm từ TF-IDF trung bình cao nhất, 5 thẻ phổ biến và các ID đại diện. |
| examples.json | Tiêu đề, đường dẫn và khoảng cách bình phương tới tâm của tối đa 3 câu gần nhất mỗi cụm. Bản sao cục bộ được bỏ qua khi git add. |
| overlap.csv | Mỗi ô đếm số câu hỏi cùng thuộc một cụm Random và một cụm K-means++. |
| matching.csv | Ghép một-một sao cho tổng ID chung lớn nhất. Jaccard bằng số ID chung chia cho số ID trong hợp hai cụm. Cần đối chiếu thêm nội dung để kết luận về chủ đề. |
| 01-sse.png | Trục ngang là số lần đã cập nhật. Điểm 0 là SSE lúc khởi tạo, điểm cuối là final_sse sau gán lại nhãn. |
| 02-shift-time.png | Độ dịch chuyển tâm lớn nhất so với ngưỡng dừng và thời gian vòng lặp. |
| 03-sizes.png | Quy mô cụm theo thứ tự giảm dần trong từng phương pháp. |
| 04-pca.png | Một phép chiếu PCA chung trên 64 chiều. Hai cụm ghép được dùng cùng màu, mã cụm gốc được giữ lại. |
| 05-tags.png | Tỷ lệ câu hỏi trong cụm mang từng thẻ trong 12 thẻ phổ biến nhất toàn mẫu. Một câu có thể mang nhiều thẻ. |

## 3. Phạm vi và giới hạn

Tính Silhouette theo từng khối khoảng cách để hạn chế RAM. Giá trị gần 1 cho thấy câu gần các điểm cùng cụm hơn các điểm thuộc cụm khác. Gần 0 thường cho thấy các nhóm khó tách. Giá trị âm cần xem lại ví dụ. PCA chỉ để vẽ, không dùng để tính Silhouette.

Đối chiếu thẻ bằng một quy tắc cố định cho cả hai phương pháp. Giữ câu có đúng một thẻ trong danh sách python, java, javascript, php, c++, c#, sql, android, ios, ruby. Các thẻ khác vẫn được phép. Ví dụ java + spring được giữ với nhãn java, java + android bị loại khỏi phép đối chiếu này. Đây là nhãn tham chiếu gần đúng. proxy_n và proxy_coverage_pct cho biết số câu và tỷ lệ được giữ. Các câu còn lại vẫn tham gia Silhouette và hồ sơ cụm.

ari_tags và ami_tags đo mức phù hợp với thẻ tham chiếu, có điều chỉnh theo mức trùng hợp ngẫu nhiên. Nếu không đủ nhóm, hai ô để trống. ari_between_runs và ami_between_runs đo mức giống nhau giữa hai cách phân cụm trên toàn bộ câu hỏi, không sử dụng thẻ. Các giá trị này không phải phần trăm chính xác.

Mỗi suggested_topic là gợi ý từ hai thẻ đứng đầu. Trước khi chốt tên, xem tỷ trọng thẻ, từ khóa và ba tiêu đề gần tâm của từng cụm. Nếu thẻ phân tán và từ khóa chung, ghi nhận cụm hỗn hợp. Cặp ghép có Jaccard thấp cần được xem độc lập. Khi dùng câu hỏi trong báo cáo, truy cập liên kết, ghi công người đăng, dẫn nguồn và giấy phép phù hợp.

## 4. Gợi ý phân tích số liệu seed 65

Hai lần chạy đều đạt giới hạn 15 vòng trước khi đạt ngưỡng 0,001. Random có SSE cuối thấp hơn 0,1441 trên tổng khoảng 16.779. Trong lần cập nhật cuối, SSE của Random giảm 36,0734 còn K-means++ giảm 3,9819. Vì vậy thứ hạng cuối rất nhạy với điểm dừng. Không suy ra cách khởi tạo nào luôn tốt hơn. Thời gian phụ thuộc thứ tự chạy và tài nguyên máy.

Mỗi vòng cập nhật ghi nhận 19.993 bản ghi vào, 16 bản ghi trung gian và 8 bản ghi ra từ reducer. Mức giảm số bản ghi so với phát từng điểm là 99,92%. Không suy từ đó ra phần trăm giảm thời gian hay số byte truyền.

## 5. Tài liệu

- [Scikit-learn, Silhouette](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.silhouette_samples.html)
- [Adjusted Rand Index](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.adjusted_rand_score.html)
- [Adjusted Mutual Information](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.adjusted_mutual_info_score.html)
