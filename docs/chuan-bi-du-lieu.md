# Chuẩn bị tiêu đề Stack Overflow để phân cụm

Dữ liệu thuộc về những người đóng góp trên Stack Overflow. Nguồn [Kaggle StackSample](https://www.kaggle.com/datasets/stackoverflow/stacksample), giấy phép [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Các biến đổi gồm lọc theo metadata, chuẩn hóa tiêu đề và lấy mẫu. Khi trình bày ví dụ, giữ liên kết câu hỏi theo Id và ghi công tác giả theo thông tin nguồn.

## Bố trí và kiểm tra

Mở PowerShell trong D:\Tan-MR-CaNhan. Giữ nguyên CSV khi giải nén vào data\raw, không lưu lại bằng Excel. Questions.csv dùng cho các bước dưới đây. Tags.csv chỉ dùng để đối chiếu sau khi hoàn thành phân cụm. Không cần tải Answers.csv nếu có thể chọn tệp riêng.

```powershell
Set-Location D:\Tan-MR-CaNhan
New-Item -ItemType Directory -Force -Path .\data\raw
Get-Item .\data\raw\Questions.csv, .\data\raw\Tags.csv | Select-Object Name,Length
git check-ignore data/raw/Questions.csv data/raw/Tags.csv data/processed/pilot/clean.jsonl
py -3.12 -m unittest discover -s tests -p "test_*.py" -v
```

Các chương trình này chỉ dùng thư viện chuẩn của Python 3.12. Chạy ở thư mục gốc bằng -m để Python tìm được các mô-đun liên quan. Mỗi lệnh ghi vào thư mục mới trong data/processed. Nếu cần chạy lại, đổi tên thư mục kết quả cũ hoặc dùng --out với đường dẫn mới rồi đổi --source ở bước kế tiếp. Dữ liệu không tự ghi đè.

## 07. Khảo sát và chọn câu hỏi

```powershell
py -3.12 -m src.preprocessing.profile_questions
```

csv.DictReader đọc theo bản ghi, kể cả khi Body chứa dấu phẩy, dấu nháy và ký tự xuống dòng. Chương trình đọc lần lượt từng câu hỏi bằng Latin-1, chỉ giữ tập mã số đã nhận để tránh trùng. Bộ đếm valid_metadata_by_year gồm những dòng có Id, ngày và điểm hợp lệ trước khi áp dụng bộ lọc. Mỗi bản ghi loại bỏ được xếp theo lý do đầu tiên gặp phải, theo thứ tự sau.

1. Id hoặc ngày tạo hoặc điểm không hợp lệ.
2. Ngoài các năm 2012–2016.
3. ClosedDate khác NA sau khi bỏ khoảng trắng ở hai đầu.
4. Score dưới 1.
5. Tiêu đề rỗng.
6. Id trùng một bản ghi đã được nhận.

Đối chiếu records bằng candidates cộng tổng các giá trị trong excluded. Nếu thiếu cột, thừa cột hoặc sai định dạng CSV, kiểm tra tệp gốc và tải lại nếu cần. Tệp trung gian 01_profile/candidates.jsonl không giữ Body.

## 08. Làm sạch tiêu đề

```powershell
py -3.12 -m src.preprocessing.clean_titles
```

Giải mã HTML, viết thường, loại một số thẻ HTML, URL và từ dừng tiếng Anh. Ví dụ, “How to parse JSON in C#?” thành “parse json csharp”. Các từ C++, C#, .NET, ASP.NET, Node.js, F# và Objective-C lần lượt thành cpp, csharp, dotnet, aspnet, nodejs, fsharp và objectivec. Tách từ ưu tiên thuật ngữ ASCII tiếng Anh, có thể bỏ một số từ ngoại ngữ. Giữ tiêu đề có ít nhất ba token sau lọc. Tệp 02_clean/eligible.jsonl chứa id, year, title và text. Chỉ text được dùng cho TF-IDF. Khi làm TF-IDF, cần giữ các token một ký tự như c và r, ví dụ dùng tokenizer=str.split, token_pattern=None.

Đối chiếu candidates bằng eligible cộng below_three_tokens. Đọc eligible_by_year để biết từng năm còn đủ mẫu hay không. Xem top_terms để kiểm tra nhiễu. Các thống kê này xuất phát từ toàn bộ tập đủ điều kiện trước lấy mẫu.

## 09. Lấy mẫu phân tầng theo năm

```powershell
py -3.12 -m src.preprocessing.sample_years --quota 200 --out data/processed/pilot
py -3.12 -m src.preprocessing.sample_years --quota 4000 --out data/processed/main20k
```

Mỗi năm có một bộ sinh số ngẫu nhiên riêng với hạt giống 65 + năm. Với hạn mức q, giữ q câu đầu đủ điều kiện. Khi gặp câu thứ n lớn hơn q, sinh một số nguyên đều từ 0 đến n−1. Nếu số này nhỏ hơn q, thay câu đang nằm ở vị trí đó. Cuối bước, mỗi câu đủ điều kiện của năm có cùng xác suất được chọn. Từng lần chạy cần giữ trong bộ nhớ tối đa 5q bản ghi cho các tầng. Sắp xếp theo năm và Id để cố định thứ tự.

Tệp clean.jsonl trong mỗi thư mục mẫu chứa mỗi câu trên một dòng JSON UTF-8. Tệp summary.json chứa tham số và số câu theo năm. Kết quả có thể tái lập khi giữ nguyên tệp nguồn, thứ tự đầu vào, phiên bản Python, mã và seed. Nếu thiếu mẫu ở một năm, chương trình dừng và nêu số lượng. Khi ấy có thể giảm cùng một hạn mức cho cả năm tầng và ghi rõ thay đổi.

Việc cấp số lượng đều theo năm giúp các năm có trọng số bằng nhau trong mẫu. Phân bố này khác phân bố tự nhiên của StackSample. Năm 2016 chỉ có dữ liệu đến đợt trích xuất tháng 10. Bộ lọc điểm và câu hỏi chưa đóng cũng ảnh hưởng phạm vi khái quát. Mẫu pilot để thử quy trình và mẫu chính có thể giao nhau. Không dùng chúng như hai tập huấn luyện và kiểm tra độc lập. Khi so sánh hai cách khởi tạo K-means, dùng chung ma trận vector được tạo một lần từ mẫu chính.

## Kiểm tra trước khi chuyển sang vector hóa

```powershell
Get-Content .\data\processed\01_profile\summary.json
Get-Content .\data\processed\02_clean\summary.json
Get-Content .\data\processed\pilot\summary.json
Get-Content .\data\processed\main20k\summary.json
Get-Content .\data\processed\pilot\clean.jsonl -Encoding UTF8 -TotalCount 3
git status --short
```

Lưu các summary.json và ảnh terminal do chính mình chạy để viết chương khảo sát. Thư mục data/processed đã được bỏ qua trên Git. Sao lưu riêng các số liệu khi chuyển máy. Ở bước này dữ liệu còn trên ổ đĩa cá nhân. Sau TF-IDF và SVD, kiểm tra các vector rỗng và đồng bộ lại danh sách Id trước khi đưa dữ liệu sạch cùng vector lên HDFS.
