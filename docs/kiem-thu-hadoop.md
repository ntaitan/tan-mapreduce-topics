# Khởi động Hadoop và kiểm tra một bước K-means

Đây là cụm giả phân tán trên một máy để thực hành. Docker Compose chạy NameNode, DataNode, ResourceManager và NodeManager trong cùng một container Linux. Cổng giao diện chỉ mở trên máy cá nhân. Môi trường sử dụng Hadoop 3.3.6 và Java 11. Không sử dụng cấu hình này làm dịch vụ công cộng.

## 1. Kiểm tra tệp trước khi chạy

Mở PowerShell trong D:\Tan-MR-CaNhan. Giải nén các tệp cùng cấp với requirements.txt. Kiểm tra bằng các lệnh sau.

```powershell
git status --short --untracked-files=all
docker compose config --quiet
docker info --format '{{.OSType}}'
```

Cần thấy linux. Lệnh config thành công thường không in gì. Đọc qua các tệp và kiểm tra tên máy tan-node trong XML khớp với compose.yaml.

| Nhóm | Tệp | Vai trò |
|---|---|---|
| 03 | infra/Dockerfile, .dockerignore | Cài Java, Hadoop và môi trường Python Linux từ requirements.txt ở thư mục gốc. Giới hạn nội dung gửi khi build. |
| 04 | infra/core-site.xml, infra/hdfs-site.xml | Đường dẫn HDFS mặc định, thư mục lưu trữ và hệ số sao chép 1 cho một DataNode. |
| 05 | infra/mapred-site.xml, infra/yarn-site.xml | Chạy MapReduce trên YARN với dịch vụ shuffle. YARN được cấp 4.096 MiB và 4 vcore. AM, mỗi map và mỗi reduce xin 1.024 MiB. |
| 06 | compose.yaml, infra/boot.sh, infra/ready.py, tests/ và hướng dẫn này | Gắn cấu hình, mở dịch vụ, kiểm tra sẵn sàng, nộp job và kiểm tra kết quả. |

## 2. Khởi động

```powershell
docker compose build node
docker compose up -d --wait --wait-timeout 240
docker compose ps
docker compose exec node hdfs dfsadmin -report
docker compose exec node yarn node -list
```

Đợi trạng thái healthy, một Live datanode và một NodeManager RUNNING. Lần đầu build cần tải bản Hadoop lớn. Nếu đường truyền bị ngắt, chạy lại lệnh build, giữ nguyên bước kiểm tra SHA-512. Máy Windows chưa cần tạo .venv cho bài thử này. Python cho job chạy trong container.

## 3. Kiểm thử

```powershell
docker compose exec node python3 tests/smoke.py
```

Mỗi lần chạy tạo một tên smoke- riêng. Tệp a.txt chứa (0,0) và (8,8). Tệp b.txt chứa (2,2) và (10,10). Tâm ban đầu là (0,0) và (10,10). Mapper chọn tâm gần nhất theo bình phương khoảng cách Euclid. Hadoop gom theo mã cụm. Reducer tính trung bình theo từng chiều.

| Mã cụm | Điểm được gán | Tâm mới | Số điểm |
|---|---|---|---|
| 0 | (0,0) và (2,2) | (1,1) | 2 |
| 1 | (8,8) và (10,10) | (9,9) | 2 |

Chỉ coi là đạt nếu có PASS. Script yêu cầu một application ID, tên job khớp, trạng thái FINISHED và SUCCEEDED, tệp _SUCCESS trên HDFS và đúng cả hai dòng kết quả. Đây là một lần cập nhật tâm để kiểm tra hạ tầng. Phần huấn luyện lặp nhiều vòng và so sánh trên StackSample sẽ thực hiện sau.

## 4. Thu thập bằng chứng từ máy của mình

- Mở http://localhost:9870 và kiểm tra Live Nodes. Trong Utilities → Browse the file system, mở /tan65/ và chọn đúng thư mục smoke- vừa in ra.
- Mở http://localhost:8088/cluster/apps và đối chiếu Application ID với terminal. Chụp màn hình có tên job và Final Status SUCCEEDED trước khi dừng cụm.
- Thư mục runs trên Windows chứa job.log, yarn.json và centers.tsv của mỗi lần chạy thành công. Đọc số liệu thực tế, giữ bản sao để viết báo cáo. Git đã bỏ qua runs. Có thể xem counters gần nhất bằng PowerShell.

```powershell
$run = Get-ChildItem .\runs -Directory -Filter 'smoke-*' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
Get-Content (Join-Path $run.FullName 'centers.tsv')
Select-String -Path (Join-Path $run.FullName 'job.log') -Pattern 'Map input records|Map output records|Reduce input records|Reduce output records|Launched map tasks'
```

Kỳ vọng 4 bản ghi đầu vào map, 4 bản ghi đầu ra map, 4 bản ghi đầu vào reduce và 2 bản ghi đầu ra reduce. Khi viết báo cáo, phân biệt dữ liệu kiểm thử này với kết quả huấn luyện trên câu hỏi lập trình.

## 5. Xử lý lỗi và dừng cụm

Nếu dịch vụ chưa sẵn sàng, xem log trước khi thử lại.

```powershell
docker compose ps -a
docker compose logs --tail 100 node
docker compose exec node jps
docker compose exec node python3 infra/ready.py
docker compose exec node bash -c 'tail -n 35 /opt/hadoop/logs/*.log'
```

Các lệnh exec cần container đang chạy. Nếu job đã nộp nhưng lỗi, kiểm tra job.log trong thư mục được in ở đầu lần chạy và đối chiếu application ID trên YARN. Nếu chưa có log, xem thông báo lỗi ngay trên terminal. Không định dạng lại NameNode để khắc phục lỗi khởi động. Nếu cổng 8088 hoặc 9870 đã dùng, đổi cổng bên trái trong compose.yaml, giữ nguyên cổng bên phải và cập nhật địa chỉ mở ở trình duyệt.

```powershell
docker compose stop
docker compose up -d --wait --wait-timeout 240
```

Lệnh đầu dừng cụm. Lệnh thứ hai dùng cho lần học tiếp theo. Không dùng docker compose down -v nếu cần giữ dữ liệu HDFS. Volume hdfs_store giữ dữ liệu qua các lần khởi động nhưng chỉ có một bản sao.

## Tài liệu kỹ thuật

- [Cài đặt Hadoop một nút](https://hadoop.apache.org/docs/r3.3.6/hadoop-project-dist/hadoop-common/SingleCluster.html)
- [Hadoop Streaming](https://hadoop.apache.org/docs/r3.3.6/hadoop-streaming/HadoopStreaming.html)
- [YARN ResourceManager REST API](https://hadoop.apache.org/docs/r3.3.6/hadoop-yarn/hadoop-yarn-site/ResourceManagerRest.html)
- [SHA-512 của Hadoop 3.3.6](https://archive.apache.org/dist/hadoop/common/hadoop-3.3.6/hadoop-3.3.6.tar.gz.sha512)
