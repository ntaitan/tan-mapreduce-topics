# Tạo vector và kiểm tra bản sao HDFS

Bộ dữ liệu gốc do cộng đồng Stack Overflow đóng góp, lấy từ [Kaggle StackSample](https://www.kaggle.com/datasets/stackoverflow/stacksample) theo [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Chỉ dùng text đã chuẩn hóa để học đặc trưng. Tệp Tags.csv dành cho hậu kiểm.

## Chạy trong PowerShell

Chạy từ thư mục dự án. Compose gắn thư mục dự án vào /study nên tệp được tạo trong container cũng xuất hiện trên Windows. Dùng cùng một môi trường cho cả hai mẫu.

```powershell
Set-Location D:\Tan-MR-CaNhan
docker compose up -d --wait --wait-timeout 240
docker compose exec -T node python -m unittest discover -s tests -p "test_*.py" -v
```

Cần các tệp clean.jsonl và summary.json từ commit 09 trong hai thư mục data/processed/pilot và data/processed/main20k. Nếu thiếu toàn bộ thư mục pilot, tạo mẫu đúng một lần từ tập đủ điều kiện.

```powershell
py -3.12 -m src.preprocessing.sample_years --quota 200 --seed 65 --out data/processed/pilot
```

### 10. TF-IDF

```powershell
docker compose exec -T node python -m src.features.tfidf pilot
docker compose exec -T node python -m src.features.tfidf main20k
```

Mỗi mẫu có một bộ từ vựng riêng. Unigram biểu diễn một từ, bigram biểu diễn hai từ liên tiếp theo thứ tự trong text. split giữ c và r. Một đặc trưng phải xuất hiện trong ít nhất 2 tiêu đề và không quá 65% số tiêu đề. Tần suất trong tiêu đề dùng 1 + ln(tf) cho từ có mặt. Số cột thực tế tối đa 12.000. Ma trận thưa lưu trong tfidf/tfidf.npz. Các tệp terms.json, idf.npy và ids.json lần lượt giữ tên cột, trọng số IDF và thứ tự câu hỏi. Xem tfidf/summary.json để biết số dòng, số cột, số hàng rỗng, phiên bản thư viện và mã kiểm tra.

### 11. Truncated SVD và chuẩn hóa

```powershell
docker compose exec -T node python -m src.features.svd pilot
docker compose exec -T node python -m src.features.svd main20k
```

Bỏ hàng TF-IDF rỗng, chiếu còn 64 chiều với random_state=65 và n_iter=7. Đây là số vòng của phép xấp xỉ SVD. Loại hàng có chuẩn L2 không vượt quá 1e-10 rồi chuẩn hóa từng vector còn lại về độ dài 1. Tệp ready/dropped.tsv lưu Id, năm và lý do loại. Giữ nguyên mẫu ban đầu. Tệp ready/summary.json phải thỏa mãn hai đẳng thức sau.

- input_rows = zero_tfidf + near_zero_svd + retained
- retained = tổng số câu trong retained_by_year

Ghi lại explained_variance_ratio_sum nhân 100 để báo cáo phần trăm phương sai giải thích của phép chiếu trước chuẩn hóa. Chỉ số này không đo độ chính xác phân cụm. Dùng retained làm số câu thực tế ở đầu vào K-means. Giữ số liệu pilot tách biệt với thực nghiệm chính.

| Tệp trong ready | Vai trò |
|---|---|
| clean.jsonl | Văn bản sạch, tiêu đề gốc, Id và năm của các câu còn lại |
| vectors.tsv | Mỗi dòng gồm Id, dấu tab và mảng JSON gồm 64 số, không có tiêu đề cột |
| tfidf.npz, terms.json | Ma trận cùng thứ tự Id và tên đặc trưng để giải thích cụm |
| components.npy | Các thành phần SVD |
| dropped.tsv, summary.json | Nhật ký loại hàng, thông số và kết quả kiểm tra |

### 12. Kiểm tra HDFS

```powershell
docker compose exec -T node python -m src.storage.publish pilot
docker compose exec -T node python -m src.storage.publish main20k
docker compose exec -T node hdfs dfs -ls -R /tan65/datasets
```

Nếu chỉ muốn kiểm tra cục bộ, thêm --check-only vào cuối lệnh publish. Khi chạy đầy đủ, chương trình kiểm tra thứ tự Id, kích thước, chuẩn L2 và mã SHA-256. Chương trình chép clean.jsonl, vectors.tsv, dropped.tsv, summary.json vào thư mục tạm trên HDFS, tải lại và so sánh SHA-256 của từng tệp trước khi đổi tên thư mục. Những tệp còn lại trong ready được giữ tại máy cá nhân. Không cần xóa volume HDFS.

Nếu đích đã có dữ liệu khớp, chạy lại publish sẽ kiểm tra lại. Nếu khác, bảo toàn dữ liệu cũ và kiểm tra xem đã thay đổi đầu vào hay chưa. Đừng dùng lệnh xóa để sửa lỗi. Các lệnh tfidf và svd từ chối ghi đè thư mục đã có. Khi cần tạo lại với cấu hình khác, sao lưu các thư mục cũ và giữ liên kết giữa phiên bản dữ liệu và kết quả.

Chụp ảnh NameNode tại http://localhost:9870 trong Utilities → Browse the file system → /tan65/datasets/main20k. Lưu kết quả PASS của hai mẫu. Bước này chạy Python trong container và sao chép vào HDFS. Minh chứng ứng dụng YARN huấn luyện K-means sẽ lấy từ các vòng MapReduce sau.

Khi so sánh Random với K-Means++, cả hai lần chạy chính phải đọc chính xác /tan65/datasets/main20k/vectors.tsv với cùng SHA-256. Chỉ đưa tệp đó vào -input của Hadoop Streaming, vì các tệp khác cùng thư mục có định dạng khác.

## Tài liệu kỹ thuật

- [TF-IDF](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)
- [Truncated SVD](https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.TruncatedSVD.html)
- [Apache Hadoop FileSystem Shell](https://hadoop.apache.org/docs/r3.3.6/hadoop-project-dist/hadoop-common/FileSystemShell.html)
