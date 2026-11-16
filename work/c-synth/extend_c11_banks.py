"""Original C wording for the four typed mixed follow-up goals; no corpus inputs."""
import json
from pathlib import Path

phrases = {
'shopping_list.add': [
 'Thêm {q} {item} vào danh sách cần mua giùm mình.',
 'Ghi trong danh sách mua sắm là cần {q} {item} nha.',
 'Danh sách đi mua đồ còn thiếu {q} {item}, thêm hộ nhé.',
 'Cho mình thêm một dòng {q} {item} ở danh sách mua sắm.',
 'Ờ, nhớ ghi {q} {item} vô danh sách cần mua nghen.',
 'À còn danh sách đi chợ, bổ sung {q} {item} giùm.',
 'Mình cần mua {q} {item}; đưa vào danh sách mua sắm nha.',
 'Bổ sung mục {item} với số lượng {q} trong danh sách cần mua.',
 'Ở danh sách mua đồ, ghi thêm {q} {item} giúp mình với.',
 'Ghi vào danh sách mua sắm cho khỏi quên: {q} {item}.',
 'Nhờ bạn cập nhật danh sách cần mua, thêm {q} {item} nha.',
 'Cho {q} {item} vào danh sách mua đồ của mình nghen.',
 'Chưa có trong danh sách mua sắm đâu, thêm {q} {item} dùm.',
 'Tạo mục cần mua {q} {item} trong danh sách mua sắm nhé.',
 'Mình còn phải mua {q} {item}, ghi vô danh sách cần mua giùm.',
 'Bạn ghi hộ {q} {item} ở danh sách mua sắm được rồi.',
 'Bên danh sách cần mua, thêm mục {item}, số lượng là {q}.',
 'Đưa {q} {item} vào danh sách mua sắm cho mình nhớ nhé.',
 'Cập nhật giùm danh sách mua đồ với {q} {item}.',
 'Danh sách cần mua thêm {q} {item} nữa nha, ghi giúp mình.'
],
'reminders.create': [
 'Tạo nhắc việc “{title}” lúc {when}, chỉ nhắc một lần nha.',
 'Nhắc mình “{title}” vào {when} thôi, không lặp lại.',
 'Đặt một nhắc việc duy nhất, nội dung “{title}”, thời gian {when}.',
 'Ờ, tới {when} nhắc mình “{title}” một lần giùm.',
 'Mình muốn nhận nhắc việc “{title}” đúng {when}, chỉ một lượt nha.',
 'Hẹn nhắc việc một lần vào {when}, ghi nội dung “{title}”.',
 'Thêm nhắc việc “{title}”, đặt {when} và không lặp nhé.',
 'Nhớ tạo lời nhắc một lần: “{title}”, vào {when} nghen.',
 'Cho mình một lời nhắc “{title}” lúc {when}, khỏi lặp lại.',
 'Đúng {when}, nhắc “{title}” giúp mình, một lần là được.',
 'À, đặt nhắc việc ở {when} với nội dung “{title}”, một lần thôi.',
 'Ghi lời nhắc “{title}” giùm, tới {when} báo một lần nha.',
 'Bổ sung nhắc việc không lặp “{title}” vào {when}.',
 'Mình cần được nhắc một lần lúc {when}: “{title}”.',
 'Hẹn đúng {when} nhắc nội dung “{title}”, đừng lặp nhé.',
 'Làm giùm nhắc việc “{title}”, chỉ báo lần này vào {when}.',
 'Nhắc việc mới tên nội dung “{title}”, lúc {when}, chế độ một lần.',
 'Giúp mình đặt lời nhắc “{title}” ở {when}; chỉ cần một lần nghen.',
 'Tạo giúp nhắc việc không lặp, nội dung “{title}”, giờ {when}.',
 'Mình chốt một lời nhắc “{title}” vào {when}, không nhắc định kỳ.'
],
'calendar.create_event': [
 'Thêm lịch “{title}” từ {when} đến {until}, tại {location}.',
 'Tạo sự kiện “{title}” ở {location}, bắt đầu {when}, kết thúc {until} nha.',
 'Đưa vào lịch cuộc hẹn “{title}”, từ {when} tới {until}, chỗ hẹn là {location}.',
 'Ờ, tạo lịch mới “{title}” tại {location} trong khoảng {when} đến {until}.',
 'Ghi lịch giúp mình: “{title}”, {when} tới {until}, địa điểm {location}.',
 'Mình có hẹn “{title}” ở {location}, lưu vào lịch từ {when} đến {until} nghen.',
 'Bổ sung sự kiện lịch “{title}”, mở đầu {when}, xong {until}, ở {location}.',
 'Cho lịch một sự kiện mới tên “{title}”, tại {location}, từ {when} đến {until}.',
 'Hẹn lịch “{title}” giùm, {when} bắt đầu và {until} kết thúc, địa điểm {location}.',
 'Lưu sự kiện “{title}” trong lịch, nơi {location}, khoảng giờ {when} đến {until}.',
 'Thêm vào lịch hẹn “{title}” ở {location}, lấy mốc {when} tới {until} nha.',
 'Mình cần tạo lịch “{title}”, bắt đầu vào {when} rồi kết thúc {until}, ở {location}.',
 'Tạo hộ cuộc hẹn trên lịch “{title}”, thời gian {when} đến {until}, tại {location}.',
 'À, lịch mới là “{title}” tại {location}, giờ bắt đầu {when}, giờ hết {until}.',
 'Đặt sự kiện lịch “{title}” từ {when} tới {until} ở {location} giùm mình.',
 'Ghi thêm một lịch hẹn “{title}”, tại {location}, bắt đầu {when} và hết {until}.',
 'Tạo một sự kiện tên “{title}” trong lịch, từ {when} đến {until}, gặp ở {location}.',
 'Lịch của mình thêm “{title}” ở {location} nha, khoảng {when} tới {until}.',
 'Thêm cuộc hẹn “{title}” vào lịch, ghi rõ {location}, bắt đầu {when} và kết thúc {until}.',
 'Mình chốt lịch “{title}” ở {location}, từ {when} đến {until}; bạn tạo giùm.'
],
 'tasks.add': [
 'Thêm việc “{title}”, hạn {when}, ưu tiên cao nha.',
 'Tạo việc mới tên “{title}”, đặt hạn {when} và mức ưu tiên cao.',
 'Đưa “{title}” vào danh sách công việc, hạn làm là {when}, ưu tiên cao nghen.',
 'Ờ, thêm công việc “{title}” giúp mình, hạn {when}, đánh ưu tiên cao.',
 'Ghi việc cần làm “{title}” với hạn {when}, mức cao nha.',
 'Mình cần một công việc mới “{title}”, ưu tiên cao, đến hạn lúc {when}.',
 'Tạo mục việc “{title}” trong danh sách công việc, hạn {when}, ưu tiên cao.',
 'Bổ sung việc “{title}”, xếp ưu tiên cao và đặt hạn {when}.',
 'Cho mình thêm việc “{title}” ở mức ưu tiên cao, hạn chót {when}.',
 'Lưu nhiệm vụ “{title}” vào công việc, ưu tiên cao, hạn {when} giùm.',
 'Thêm vào app công việc: “{title}”, hết hạn {when}, ưu tiên cao nhé.',
 'Việc mới của mình là “{title}”, hạn {when}; ghi ở mức ưu tiên cao nha.',
 'Nhờ bạn tạo công việc “{title}” với độ ưu tiên cao và hạn {when}.',
 'Ghi công việc “{title}” vào danh sách, thời hạn {when}, ưu tiên cao nghen.',
 'Mình chốt thêm việc “{title}”, mức cao, cần xong trước hạn {when}.',
 'Tạo giùm nhiệm vụ “{title}” trong app công việc, ưu tiên cao, hạn {when}.',
 'Bên danh sách công việc thêm “{title}”, gắn hạn {when} và ưu tiên cao.',
 'À, mình còn việc “{title}”, tạo mới với hạn {when}, ưu tiên cao.',
 'Ghi một công việc mới “{title}” nhé; hạn vào {when}, ưu tiên cao.',
 'Thêm việc “{title}” hộ mình, đánh mức ưu tiên cao, hạn chót là {when}.'
 ]
}
values={'titles':['Sắp xếp ngăn bàn','Chuẩn bị túi vải','Kiểm tra bình nước','Xếp lại giá sách','Gấp áo khoác','Lau chiếc bàn nhỏ','Sắp xếp bút màu','Chuẩn bị giấy nháp','Kiểm tra hộp bút','Gom giấy tái chế'], 'items':['khăn tay nhỏ','bìa hồ sơ','dây buộc tóc','miếng rửa bát','khay đựng bút','móc treo chìa khóa','hộp đựng khăn','túi đựng bút'], 'locations':['Phòng Mây Hồng','Sảnh Gió Nhẹ','Góc Trúc Xanh','Phòng Lá Nâu','Sảnh Suối Nhỏ']}
for p in Path('work/c-synth/banks').glob('*.yaml'):
 bank=json.loads(p.read_text());bank['mixed_actions']=phrases;bank['mixed_values']=values;bank['mixed_dates']=['ngày {day}/{month}/{year}','{offset} ngày nữa'];p.write_text(json.dumps(bank,ensure_ascii=False,indent=2)+'\n')
print('Added 80 independently authored mixed follow-up phrasings to each of 11 app banks')
