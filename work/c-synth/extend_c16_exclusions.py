"""C-authored wording for observed-list conditions; no corpus input."""
import json
from pathlib import Path

pantry = [
    "Ờ, xem tủ bếp rồi trừ {q} {unit} ở mỗi món còn đủ, riêng {excluded} thì giữ nguyên nha.",
    "Mình dùng mỗi món {q} {unit}, trừ {excluded}. Tra danh sách trước, món nào thiếu thì bỏ qua nhé.",
    "Mở danh sách đồ trong bếp giùm, món nào đủ {q} {unit} thì ghi đã dùng bấy nhiêu, đừng đụng tới {excluded}.",
    "Xem kho bếp nha, bớt mỗi món {q} {unit} nếu còn đủ, ngoại trừ {excluded} nghen.",
    "Cho mình kiểm tra tủ bếp rồi ghi tiêu thụ {q} {unit} cho từng món đủ số đó; riêng {excluded} không dùng.",
    "Tra các món đang có, bỏ {excluded} ra; món còn ít nhất {q} {unit} thì trừ đúng {q} {unit} dùm mình.",
    "Mình muốn bớt {q} {unit} mỗi loại trong tủ, chỉ làm với loại còn đủ thôi. Xem trước rồi bỏ qua {excluded} nha.",
    "Coi danh sách trong bếp giúp, dùng {q} {unit} ở từng món còn đủ hàng, trừ món {excluded} ra nghen.",
    "À, xem đồ trong tủ rồi đánh dấu đã dùng mỗi món {q} {unit}; món thiếu số đó hoặc tên {excluded} thì để yên.",
    "Lấy danh sách tủ bếp ra nhé, từng món đủ {q} {unit} thì ghi dùng {q} {unit}, riêng {excluded} khỏi ghi.",
    "Tra tủ bếp giùm mình; ngoài {excluded}, món nào còn đủ thì trừ {q} {unit}, món thiếu không trừ.",
    "Mình đã dùng {q} {unit} của mỗi loại còn đủ trong tủ, ngoại trừ {excluded}. Kiểm tra danh sách rồi cập nhật giúp.",
    "Xem các món còn lại trong bếp; mỗi món đủ thì bớt {q} {unit}, nhưng hổng dùng {excluded} nha.",
    "Dò danh sách đồ bếp rồi ghi đã dùng {q} {unit} từng món đủ số lượng, bỏ riêng {excluded} ra nhé.",
    "Mở tủ bếp giúp mình, ngoài món {excluded} thì loại nào có đủ {q} {unit} cứ trừ đúng số đó.",
    "Ờ, tra kho bếp, mỗi món còn từ {q} {unit} trở lên thì ghi dùng {q} {unit}; {excluded} giữ lại nguyên.",
    "Kiểm tra danh sách rồi trừ mỗi món {q} {unit}, chỉ trừ khi đủ, và nhớ loại {excluded} ra nha.",
    "Xem toàn bộ tủ bếp nghen; bớt {q} {unit} ở mọi món đủ số đó, ngoại trừ {excluded} thôi.",
    "Mình nhờ xem tủ bếp rồi ghi tiêu thụ {q} {unit} cho từng món có đủ. Món {excluded} và món thiếu thì bỏ qua.",
    "Tra đồ trong bếp cho mình, loại nào đủ thì dùng {q} {unit} mỗi loại; riêng {excluded} đừng thay đổi nhé.",
]
habits = [
    "Mình làm xong mọi thói quen {day}, trừ {excluded}. Xem danh sách rồi ghi giúp những việc chưa được ghi ngày đó nha.",
    "Ờ, {day} mình hoàn tất hết các thói quen ngoài {excluded}; tra danh sách rồi ghi, mục đã ghi ngày đó thì bỏ qua.",
    "Coi danh sách thói quen giùm, {day} mình làm hết trừ {excluded}. Chỉ đánh dấu những mục chưa ghi cho ngày đó thôi.",
    "Tra các thói quen nhé, {day} mình đã hoàn thành tất cả ngoài {excluded}; cái nào đã ghi ngày đó rồi thì đừng ghi nữa.",
    "Mình đã làm đủ các thói quen {day}, riêng {excluded} chưa làm. Xem danh sách và ghi các mục còn chưa ghi ngày ấy.",
    "Mở danh sách lên nha, {day} mọi thói quen đều xong trừ {excluded}; ghi giúp, bỏ qua mục đã được ghi đúng ngày đó.",
    "À, {day} mình xong hết ngoài {excluded}. Tra danh sách thói quen rồi đánh dấu phần chưa ghi ngày đó giùm.",
    "Xem các thói quen của mình, ghi đã hoàn thành {day} cho mọi mục ngoài {excluded}, nhưng mục đã ghi ngày đó thì giữ nguyên.",
    "{day} mình hoàn thành mọi thói quen trừ {excluded} nghen. Tra trước rồi chỉ ghi những mục chưa ghi cho ngày ấy.",
    "Coi danh sách nha, thói quen nào mình cũng đã làm {day}, ngoại trừ {excluded}; mục đã ghi ngày đó rồi hổng ghi lại.",
    "Cho xem các thói quen rồi ghi hoàn thành {day} hết, trừ {excluded}. Bỏ qua những mục đã có ghi nhận ngày đó nhé.",
    "Mình xác nhận {day} làm xong hết thói quen ngoài {excluded}; kiểm tra danh sách rồi ghi các mục chưa ghi ngày đó thôi.",
    "Tra danh sách giùm, mọi thói quen {day} đều hoàn tất ngoại trừ {excluded}; chỉ ghi phần còn thiếu ghi nhận ngày ấy.",
    "Mở thói quen lên, {day} mình xong mọi mục trừ {excluded}. Mục nào đã đánh dấu ngày ấy thì bỏ qua, còn lại ghi giúp.",
    "Mình làm xong tất cả {day}, riêng {excluded} thì chưa. Xem danh sách thói quen và ghi, đừng lặp mục đã ghi ngày đó.",
    "Kiểm tra thói quen rồi đánh dấu đã làm {day} cho mọi việc ngoài {excluded}; việc đã ghi ngày đó thì không làm lại nha.",
    "Ờ, danh sách thói quen {day} mình làm xong hết trừ {excluded}. Tra rồi ghi những mục chưa được đánh dấu ngày đó nghen.",
    "{day} mọi thói quen của mình đều xong, ngoại trừ {excluded}. Xem danh sách giúp rồi bổ sung các mục chưa ghi ngày đó.",
    "Nhờ xem thói quen và ghi hoàn thành {day} hết ngoài {excluded}; cái nào đã có ghi nhận ngày ấy rồi thì để nguyên nhé.",
    "Tra các thói quen của mình nha, {day} mình hoàn tất mọi mục trừ {excluded}; ghi giúp những mục chưa ghi cho ngày ấy.",
]
for app, phrases in (("pantry", pantry), ("habit_tracker", habits)):
    path = Path("work/c-synth/banks") / (app + ".yaml")
    bank = json.loads(path.read_text())
    assert "list_exclusions" not in bank
    assert len(set(phrases)) == 20
    bank["list_exclusions"] = {
        "phrases": phrases,
        "unit": "gói",
        "days": {"today": "hôm nay", "yesterday": "hôm qua"},
        "logic_words": ["trừ", "ngoài", "ngoại", "riêng", "đủ", "thiếu", "ít", "nhất", "mỗi", "mọi", "tất", "cả", "chưa", "đã", "không", "đừng", "hổng", "bỏ", "qua", "giữ", "nguyên"],
    }
    path.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n")
print("Two app banks now have 20 observed-list exclusion forms each")
