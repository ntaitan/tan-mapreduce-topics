# MapReduce K-Means Topic Clustering

## Thông tin sinh viên

- Họ và tên: Nguyễn Tài Tân
- Môn học: Phân tích dữ liệu lớn

## Tên đề tài

Áp dụng mô hình MapReduce vào thuật toán K-means
để phân cụm chủ đề các câu hỏi lập trình.

## Mục tiêu

Xây dựng hệ thống phân cụm câu hỏi lập trình
trên nền tảng Apache Hadoop MapReduce.

Nghiên cứu ảnh hưởng của phương pháp khởi tạo
tâm cụm đối với chất lượng và khả năng hội tụ
của thuật toán K-Means.

## Phương pháp dự kiến

- Stratified Sampling
- TF-IDF Unigram và Bigram
- Truncated SVD
- Euclidean K-Means
- Hadoop Streaming
- In-Mapper Combining

## Thực nghiệm

So sánh hai phương pháp khởi tạo tâm cụm:

- Random Initialization
- K-Means++

## Chỉ số đánh giá

- SSE
- Silhouette Score
- Adjusted Rand Index
- Adjusted Mutual Information
- Số vòng lặp
- Thời gian thực thi

## Nguồn dữ liệu

Stack Overflow – Kaggle StackSample

https://www.kaggle.com/datasets/stackoverflow/stacksample

Giấy phép dữ liệu: CC BY-SA 3.0

https://creativecommons.org/licenses/by-sa/3.0/