# K-means Euclid trên Hadoop Streaming

Dữ liệu từ cộng đồng Stack Overflow qua [Kaggle StackSample](https://www.kaggle.com/datasets/stackoverflow/stacksample) theo [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Huấn luyện chỉ đọc vector sinh từ tiêu đề. Không dùng Tags.csv. Hệ thống chạy giả phân tán trên một máy.

## Từ commit 13 đến 17

| Commit | Mã nguồn | Điểm cần hiểu |
|---|---|---|
| 13 | src/mapreduce/initialize.py | Hai cách chọn K tâm ban đầu từ các điểm dữ liệu. Cùng seed cho cùng điểm đầu tiên. Random rút đều từ các điểm chưa trùng tâm. K-means++ rút với xác suất tỉ lệ khoảng cách bình phương tới tâm gần nhất. |
| 14 | src/mapreduce/mapper.py | Mỗi mapper giữ tối đa K nhóm với số điểm, tổng theo từng chiều và tổng bình phương khoảng cách. Khi bằng khoảng cách, chọn mã cụm nhỏ nhất. |
| 15 | src/mapreduce/reducer.py | Sau shuffle, chia tổng tọa độ của mọi mapper cho tổng số điểm trong cụm. Chẳng hạn nhóm thứ nhất có 1 điểm ở 0, nhóm thứ hai có 3 điểm ở 4 thì tâm bằng 3. |
| 16 | src/mapreduce/streaming.py, train.py | Driver đọc vector từ HDFS, đối chiếu SHA-256 với summary.json cục bộ và khởi tạo bằng NumPy. Mỗi vòng cập nhật là một job YARN. Driver giữ nguyên tâm cũ nếu cụm rỗng. Cuối cùng một job chỉ dùng mapper gán lại nhãn. |
| 17 | tests/test_kmeans.py | Kiểm tra bộ sinh số, gộp kết quả, cụm rỗng, trường hợp hòa, lỗi dữ liệu, SSE và trạng thái ứng dụng. |

Khởi tạo và đối chiếu kết quả cuối dùng bộ nhớ driver, phù hợp quy mô hiện tại. Mapper và reducer chỉ cần thư viện chuẩn của Python. Dữ liệu được chuẩn hóa L2 trước khi huấn luyện. Các tâm là trung bình cộng trong không gian 64 chiều và không được chuẩn hóa lại. Đây là K-means Euclid.

## Chuẩn bị và kiểm thử

Chạy từng lệnh từ PowerShell của VS Code trong D:\Tan-MR-CaNhan. Không cần build lại vì thư mục hiện tại đã được gắn vào /study.

```powershell
docker compose up -d --wait --wait-timeout 240
docker compose exec -T node python -m unittest discover -s tests -p "test_kmeans.py" -v
docker compose exec -T node yarn node -list
docker compose exec -T node hdfs dfs -ls /tan65/datasets/pilot
```

Kiểm tra đủ 13 test OK và một NodeManager RUNNING. Test mô phỏng không thay thế minh chứng từ YARN.

## Chạy pilot

```powershell
docker compose exec -T node python -u -m src.mapreduce.train pilot --init plus --name pilot-plus65 --max-iter 3
Get-Content .\runs\pilot-plus65\result.json
Import-Csv .\runs\pilot-plus65\history.csv | Format-Table -AutoSize
docker compose exec -T node hdfs dfs -ls /tan65/runs/pilot-plus65
docker compose exec -T node hdfs dfs -ls /tan65/runs/pilot-plus65/labels
```

Tối đa ba job cập nhật và một job gán nhãn. Kết quả pilot dùng để kiểm tra luồng dữ liệu. Chương trình chỉ in PASS khi đã kiểm tra các job, số lượng và ID nhãn, khoảng cách tới tâm gần nhất, tính không tăng của SSE và lưu kết quả lên HDFS. Số dòng pilot dựa trên retained của chính mẫu đó. Dòng PASS kèm max_iter nghĩa là đã đạt giới hạn vòng lặp, chưa đạt ngưỡng dịch chuyển.

## Thực nghiệm chính sau khi pilot đạt

Chạy tuần tự để hai lần không cạnh tranh tài nguyên. Đảm bảo máy không chuyển sang chế độ ngủ. Nếu một lần chạy dừng giữa chừng, giữ nguyên thư mục để kiểm tra và chọn tên mới khi chạy lại. Mỗi thí nghiệm tạo tối đa 16 ứng dụng YARN.

```powershell
docker compose exec -T node python -u -m src.mapreduce.train main20k --init random --name main-random65 --k 8 --seed 65 --tol 0.001 --max-iter 15
docker compose exec -T node python -u -m src.mapreduce.train main20k --init plus --name main-plus65 --k 8 --seed 65 --tol 0.001 --max-iter 15
```

Hai lần phải dùng cùng SHA-256, cùng n, k, seed, tol và max_iter. Mỗi lần cần có đủ nhãn cho 19.993 ID nếu dùng đúng dữ liệu main20k của commit 12 hiện tại. Xem nhanh bằng PowerShell.

```powershell
$a = Get-Content .\runs\main-random65\result.json -Raw | ConvertFrom-Json
$b = Get-Content .\runs\main-plus65\result.json -Raw | ConvertFrom-Json
$a.sha256 -eq $b.sha256
$a, $b | Select-Object init,n,iterations,converged,final_sse,loop_seconds | Format-Table -AutoSize
```

Một seed cho phép mô tả lần chạy hiện tại. Khi cần rút kết luận về độ ổn định, lặp các cặp seed 66 và 67 với tên mới. Thời gian còn chịu ảnh hưởng khởi động JVM, xếp lịch và tải nền.

## Đọc và giữ bằng chứng

- HDFS tại /tan65/runs/TEN_LAN_CHAY chứa params.json, centers-00.json, các tâm sau từng vòng, thư mục iter-XX, labels/part-*, history.csv và result.json. Tên ban đầu là pilot-plus65, main-random65 hoặc main-plus65.
- Trên Windows, runs/TEN_LAN_CHAY có thêm log từng job, phản hồi trạng thái YARN và labels.tsv sắp lại theo thứ tự ID đầu vào. Mỗi dòng nhãn gồm Id, tab và [mã cụm, khoảng cách bình phương]. Thư mục runs bị Git bỏ qua nên cần lưu riêng minh chứng.
- Xem [ResourceManager](http://localhost:8088/cluster/apps) và chụp tên Tan65-..., ID, FINISHED, SUCCEEDED. Xem [NameNode](http://localhost:9870) trong Utilities → Browse the file system. Chụp các tâm và tệp nhãn. Lưu ảnh trước khi dừng cụm.
- Trong history.csv, sse_before_update là SSE theo các tâm đầu vòng. max_shift là khoảng cách Euclid lớn nhất giữa tâm cũ và mới. Nếu max_shift ≤ 0,001 thì converged=true. Khi đạt giới hạn mà chưa hội tụ, báo cáo đúng stop_reason=max_iter.
- final_sse trong result.json dùng nhãn tính lại theo tâm cuối. So sánh final_sse của hai cách khởi tạo trên cùng dữ liệu. Không lấy SSE dòng cuối trong CSV thay cho final_sse. cluster_sizes chứa cả số 0 nếu cụm rỗng.
- init_seconds đo chọn tâm. loop_seconds gồm các job cập nhật và lưu tâm. loop_and_assignment_seconds gồm cả thời gian gán nhãn và kiểm tra cuối. Dùng cùng định nghĩa thời gian cho mọi lần chạy.
- Số byte tệp không cho biết chính xác số dòng. Dùng các counters Map input records, Map output records, Reduce input records, Reduce output records trong log để minh họa tác dụng gộp cục bộ. Với mỗi mapper, số bản ghi phát ra ở một vòng cập nhật không vượt quá K.

```powershell
Select-String -Path .\runs\pilot-plus65\iter-01.log -Pattern 'Launched map tasks|Map input records|Map output records|Reduce input records|Reduce output records|updatePoints|reducePoints'
```

## Nếu có lỗi

Chọn đúng log ứng với tên job cuối trên terminal. Ví dụ khi lỗi vòng đầu của pilot, kiểm tra các lệnh sau.

```powershell
Get-Content .\runs\pilot-plus65\iter-01.log -Tail 80
docker compose ps
docker compose exec -T node yarn node -list
docker compose exec -T node hdfs dfs -ls /tan65/datasets/pilot
```

Nếu có lỗi SHA-256, kiểm tra lại bằng lệnh publish của commit 12 cho đúng mẫu. Không xóa dữ liệu đang có. Nếu gặp FileExistsError, đổi --name thành pilot-plus65-v2 và thay tên trong các lệnh xem kết quả. Nếu ở giai đoạn gán nhãn, đọc labels.log.

Tài liệu Apache Hadoop 3.3.6 gồm [Hadoop Streaming](https://hadoop.apache.org/docs/r3.3.6/hadoop-streaming/HadoopStreaming.html) và [ResourceManager REST API](https://hadoop.apache.org/docs/r3.3.6/hadoop-yarn/hadoop-yarn-site/ResourceManagerRest.html).
