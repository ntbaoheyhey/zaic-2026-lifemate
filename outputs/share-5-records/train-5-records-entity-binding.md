# 5 record gốc từ train/train.jsonl

Nguồn: `train+public_test/train/train.jsonl` (sha256 `24c42c79…41a8`). Chỉ giữ `audio_text`, `context`, `history`, `label.tool_calls`.

## train_0055

**audio_text:** Tắt hết đèn tầng 2, trừ phòng nào đang bật điều hoà thì để nguyên nhé.

**label.tool_calls:**
```json
[
  {
    "name": "smart_home.get_status",
    "arguments": {}
  },
  {
    "name": "smart_home.light_set",
    "arguments": {
      "device_id": "light_office",
      "power": "off"
    }
  },
  {
    "name": "smart_home.light_set",
    "arguments": {
      "device_id": "light_bedroom2",
      "power": "off"
    }
  }
]
```

**history:**
```json
[]
```

**context:**
```json
{
  "current_time": "2026-11-16T12:15:00+07:00",
  "timezone": "Asia/Ho_Chi_Minh",
  "location": {
    "lat": 21.0285,
    "lng": 105.8542
  },
  "user_profile": {
    "name": "Anh Khoa",
    "home_address": "25 Láng Hạ, Đống Đa, Hà Nội",
    "work_address": "Tòa nhà Kim Cương, Nam Từ Liêm, Hà Nội",
    "city": "Hà Nội"
  },
  "installed_apps": {
    "smart_home": {
      "tools": [
        "smart_home.get_status",
        "smart_home.light_set",
        "smart_home.fan_set",
        "smart_home.climate_set",
        "smart_home.switch_set",
        "smart_home.scene_run"
      ]
    },
    "gold_price": {
      "tools": [
        "gold_price.get_price"
      ]
    },
    "fuel_price": {
      "tools": [
        "fuel_price.get_price"
      ]
    },
    "banking": {
      "tools": [
        "banking.get_balance",
        "banking.list_transactions",
        "banking.list_beneficiaries",
        "banking.transfer",
        "banking.open_savings"
      ]
    },
    "weather": {
      "tools": [
        "weather.get_current",
        "weather.get_forecast"
      ]
    },
    "food_delivery": {
      "tools": [
        "food_delivery.list_restaurants",
        "food_delivery.get_menu",
        "food_delivery.order_history",
        "food_delivery.place_order",
        "food_delivery.cancel_order"
      ]
    },
    "ride_hailing": {
      "tools": [
        "ride_hailing.get_quotes",
        "ride_hailing.book",
        "ride_hailing.cancel",
        "ride_hailing.get_ride"
      ]
    },
    "ewallet": {
      "tools": [
        "ewallet.get_balance",
        "ewallet.transfer",
        "ewallet.topup_mobile",
        "ewallet.pay_qr"
      ]
    },
    "contacts": {
      "tools": [
        "contacts.search",
        "contacts.get",
        "contacts.update"
      ]
    },
    "tv": {
      "tools": [
        "tv.guide",
        "tv.tune",
        "tv.control",
        "tv.record"
      ]
    },
    "medication": {
      "tools": [
        "medication.list",
        "medication.add",
        "medication.log_taken",
        "medication.remove"
      ]
    },
    "calendar": {
      "tools": [
        "calendar.list_events",
        "calendar.create_event",
        "calendar.update_event",
        "calendar.cancel_event"
      ]
    },
    "sms": {
      "tools": [
        "sms.send",
        "sms.read_recent"
      ]
    }
  }
}
```

## train_0129

**audio_text:** Tắt hết đèn tầng hai đi, trừ phòng nào đang bật điều hoà thì cứ để nguyên đèn nhé.

**label.tool_calls:**
```json
[
  {
    "name": "smart_home.get_status",
    "arguments": {}
  },
  {
    "name": "smart_home.light_set",
    "arguments": {
      "device_id": "light_office",
      "power": "off"
    }
  },
  {
    "name": "smart_home.light_set",
    "arguments": {
      "device_id": "light_bedroom2",
      "power": "off"
    }
  }
]
```

**history:**
```json
[]
```

**context:**
```json
{
  "current_time": "2026-11-14T20:10:00+07:00",
  "timezone": "Asia/Ho_Chi_Minh",
  "location": {
    "lat": 21.0285,
    "lng": 105.8542
  },
  "user_profile": {
    "name": "Chị Hoa",
    "home_address": "25 Láng Hạ, Đống Đa, Hà Nội",
    "work_address": "Tòa nhà Kim Cương, Nam Từ Liêm, Hà Nội",
    "city": "Hà Nội"
  },
  "installed_apps": {
    "smart_home": {
      "tools": [
        "smart_home.get_status",
        "smart_home.light_set",
        "smart_home.fan_set",
        "smart_home.climate_set",
        "smart_home.switch_set",
        "smart_home.scene_run"
      ]
    },
    "tv": {
      "tools": [
        "tv.guide",
        "tv.tune",
        "tv.control",
        "tv.record"
      ]
    },
    "ride_hailing": {
      "tools": [
        "ride_hailing.get_quotes",
        "ride_hailing.book",
        "ride_hailing.cancel",
        "ride_hailing.get_ride"
      ]
    },
    "music": {
      "tools": [
        "music.list_tracks",
        "music.play",
        "music.control",
        "music.add_to_playlist"
      ]
    },
    "ewallet": {
      "tools": [
        "ewallet.get_balance",
        "ewallet.transfer",
        "ewallet.topup_mobile",
        "ewallet.pay_qr"
      ]
    },
    "reminders": {
      "tools": [
        "reminders.list",
        "reminders.create",
        "reminders.complete",
        "reminders.delete"
      ]
    },
    "phone": {
      "tools": [
        "phone.call",
        "phone.recent_calls"
      ]
    },
    "calendar": {
      "tools": [
        "calendar.list_events",
        "calendar.create_event",
        "calendar.update_event",
        "calendar.cancel_event"
      ]
    },
    "chat_ott": {
      "tools": [
        "chat_ott.list_chats",
        "chat_ott.read_chat",
        "chat_ott.send_message",
        "chat_ott.send_location",
        "chat_ott.call"
      ]
    }
  }
}
```

## train_0091

**audio_text:** Tất cả hoá đơn tới hạn trong vòng năm ngày tới thì thanh toán qua ngân hàng, còn hoá đơn nào trên 500 nghìn thì chừa ra, chưa trả nhé.

**label.tool_calls:**
```json
[
  {
    "name": "bill_payment.list_bills",
    "arguments": {}
  },
  {
    "name": "bill_payment.pay",
    "arguments": {
      "bill_id": "bill_02",
      "source": "bank"
    }
  },
  {
    "name": "bill_payment.pay",
    "arguments": {
      "bill_id": "bill_03",
      "source": "bank"
    }
  }
]
```

**history:**
```json
[
  {
    "role": "user",
    "audio": "audio/train_0091/train_0091_u1.wav",
    "audio_text": "Bật điều hoà phòng khách 25 độ giúp tôi."
  },
  {
    "role": "assistant",
    "text": "Đã bật điều hoà phòng khách ở 25 độ.",
    "tool_calls": [
      {
        "name": "smart_home.get_status",
        "arguments": {
          "room": "phòng khách"
        }
      },
      {
        "name": "smart_home.climate_set",
        "arguments": {
          "device_id": "ac_living",
          "mode": "cool",
          "temperature": 25
        }
      }
    ],
    "tool_results": [
      {
        "ok": true,
        "devices": [
          {
            "id": "light_living",
            "name": "đèn phòng khách",
            "type": "light",
            "room": "phòng khách",
            "floor": 1,
            "state": {
              "power": "off",
              "brightness": 80
            }
          },
          {
            "id": "ac_living",
            "name": "điều hoà phòng khách",
            "type": "climate",
            "room": "phòng khách",
            "floor": 1,
            "state": {
              "mode": "off",
              "temperature": 27
            }
          },
          {
            "id": "fan_living",
            "name": "quạt phòng khách",
            "type": "fan",
            "room": "phòng khách",
            "floor": 1,
            "state": {
              "power": "off",
              "speed": 2
            }
          }
        ]
      },
      {
        "ok": true,
        "item": {
          "id": "ac_living",
          "name": "điều hoà phòng khách",
          "type": "climate",
          "room": "phòng khách",
          "floor": 1,
          "state": {
            "mode": "cool",
            "temperature": 25
          }
        }
      }
    ]
  },
  {
    "role": "user",
    "audio": "audio/train_0091/train_0091_u2.wav",
    "audio_text": "Quanh đây có quán bún bò nào không?"
  },
  {
    "role": "assistant",
    "text": "Có Bún bò Huế Cô Ba.",
    "tool_calls": [
      {
        "name": "food_delivery.list_restaurants",
        "arguments": {}
      }
    ],
    "tool_results": [
      {
        "ok": true,
        "restaurants": [
          {
            "id": "rest_01",
            "name": "Bún bò Huế Cô Ba",
            "tags": [
              "bún bò",
              "món Huế"
            ],
            "rating": 4.5
          },
          {
            "id": "rest_02",
            "name": "Cơm tấm Sài Gòn 168",
            "tags": [
              "cơm tấm",
              "cơm"
            ],
            "rating": 4.5
          },
          {
            "id": "rest_03",
            "name": "Pizza Nhà Làm",
            "tags": [
              "pizza",
              "món Ý"
            ],
            "rating": 4.5
          },
          {
            "id": "rest_04",
            "name": "Trà sữa Nhà Mèo",
            "tags": [
              "trà sữa",
              "đồ uống"
            ],
            "rating": 4.5
          }
        ]
      }
    ]
  },
  {
    "role": "user",
    "audio": "audio/train_0091/train_0091_u3.wav",
    "audio_text": "Vàng SJC chiều nay bao nhiêu rồi?"
  },
  {
    "role": "assistant",
    "text": "Vàng SJC hôm nay mua vào 124.9 triệu, bán ra 126.9 triệu một lượng.",
    "tool_calls": [
      {
        "name": "gold_price.get_price",
        "arguments": {
          "type": "sjc"
        }
      }
    ],
    "tool_results": [
      {
        "ok": true,
        "prices": [
          {
            "type": "sjc",
            "buy": 124900000,
            "sell": 126900000,
            "unit": "VND/lượng"
          }
        ]
      }
    ]
  }
]
```

**context:**
```json
{
  "current_time": "2026-11-18T13:30:00+07:00",
  "timezone": "Asia/Ho_Chi_Minh",
  "location": {
    "lat": 21.0285,
    "lng": 105.8542
  },
  "user_profile": {
    "name": "Bác Tư",
    "home_address": "25 Láng Hạ, Đống Đa, Hà Nội",
    "work_address": "Tòa nhà Kim Cương, Nam Từ Liêm, Hà Nội",
    "city": "Hà Nội"
  },
  "installed_apps": {
    "bill_payment": {
      "tools": [
        "bill_payment.list_bills",
        "bill_payment.pay",
        "bill_payment.schedule_autopay"
      ]
    },
    "banking": {
      "tools": [
        "banking.get_balance",
        "banking.list_transactions",
        "banking.list_beneficiaries",
        "banking.transfer",
        "banking.open_savings"
      ]
    },
    "phone": {
      "tools": [
        "phone.call",
        "phone.recent_calls"
      ]
    },
    "smart_home": {
      "tools": [
        "smart_home.get_status",
        "smart_home.light_set",
        "smart_home.fan_set",
        "smart_home.climate_set",
        "smart_home.switch_set",
        "smart_home.scene_run"
      ]
    },
    "calendar": {
      "tools": [
        "calendar.list_events",
        "calendar.create_event",
        "calendar.update_event",
        "calendar.cancel_event"
      ]
    },
    "gold_price": {
      "tools": [
        "gold_price.get_price"
      ]
    },
    "ewallet": {
      "tools": [
        "ewallet.get_balance",
        "ewallet.transfer",
        "ewallet.topup_mobile",
        "ewallet.pay_qr"
      ]
    },
    "weather": {
      "tools": [
        "weather.get_current",
        "weather.get_forecast"
      ]
    },
    "tv": {
      "tools": [
        "tv.guide",
        "tv.tune",
        "tv.control",
        "tv.record"
      ]
    },
    "reminders": {
      "tools": [
        "reminders.list",
        "reminders.create",
        "reminders.complete",
        "reminders.delete"
      ]
    },
    "food_delivery": {
      "tools": [
        "food_delivery.list_restaurants",
        "food_delivery.get_menu",
        "food_delivery.order_history",
        "food_delivery.place_order",
        "food_delivery.cancel_order"
      ]
    },
    "contacts": {
      "tools": [
        "contacts.search",
        "contacts.get",
        "contacts.update"
      ]
    }
  }
}
```

## train_0087

**audio_text:** Em chuyển cho Trần Văn Tuấn đúng tiền nước tháng này, chủ nhà Phạm Hùng đúng tiền điện, trừ vào tài khoản thanh toán, không đủ cả hai khoản thì rút tiết kiệm ra nhé.

**label.tool_calls:**
```json
[
  {
    "name": "bill_payment.list_bills",
    "arguments": {}
  },
  {
    "name": "banking.get_balance",
    "arguments": {}
  },
  {
    "name": "banking.list_beneficiaries",
    "arguments": {}
  },
  {
    "name": "banking.transfer",
    "arguments": {
      "from_account_id": "acc_02",
      "beneficiary_id": "ben_03",
      "amount": 209000
    }
  },
  {
    "name": "banking.transfer",
    "arguments": {
      "from_account_id": "acc_02",
      "beneficiary_id": "ben_01",
      "amount": 848000
    }
  }
]
```

**history:**
```json
[
  {
    "role": "user",
    "audio": "audio/train_0087/train_0087_u1.wav",
    "audio_text": "Ví của chị còn được bao nhiêu?"
  },
  {
    "role": "assistant",
    "text": "Ví còn 620 nghìn.",
    "tool_calls": [
      {
        "name": "ewallet.get_balance",
        "arguments": {}
      }
    ],
    "tool_results": [
      {
        "ok": true,
        "balance": 620000
      }
    ]
  },
  {
    "role": "user",
    "audio": "audio/train_0087/train_0087_u2.wav",
    "audio_text": "Ngoài trời giờ thế nào, nóng lắm không?"
  },
  {
    "role": "assistant",
    "text": "Hiện tại TP.HCM nhiều mây, khoảng 33 độ.",
    "tool_calls": [
      {
        "name": "weather.get_current",
        "arguments": {}
      }
    ],
    "tool_results": [
      {
        "ok": true,
        "current": [
          {
            "location": "TP.HCM",
            "temperature_c": 33,
            "condition": "nhiều mây"
          }
        ]
      }
    ]
  },
  {
    "role": "user",
    "audio": "audio/train_0087/train_0087_u3.wav",
    "audio_text": "Vàng SJC hôm nay giá cả sao rồi?"
  },
  {
    "role": "assistant",
    "text": "Vàng SJC hôm nay mua vào 118.5 triệu, bán ra 120.5 triệu một lượng.",
    "tool_calls": [
      {
        "name": "gold_price.get_price",
        "arguments": {
          "type": "sjc"
        }
      }
    ],
    "tool_results": [
      {
        "ok": true,
        "prices": [
          {
            "type": "sjc",
            "buy": 118500000,
            "sell": 120500000,
            "unit": "VND/lượng"
          }
        ]
      }
    ]
  },
  {
    "role": "user",
    "audio": "audio/train_0087/train_0087_u4.wav",
    "audio_text": "Mở tivi kênh HTV7 giúp chị."
  },
  {
    "role": "assistant",
    "text": "Đã chuyển sang HTV7.",
    "tool_calls": [
      {
        "name": "tv.guide",
        "arguments": {}
      },
      {
        "name": "tv.tune",
        "arguments": {
          "channel": "HTV7"
        }
      }
    ],
    "tool_results": [
      {
        "ok": true,
        "programs": [],
        "channels": [
          "VTV1",
          "VTV3",
          "VTV6",
          "HTV7",
          "S+ Sport",
          "SCTV9"
        ]
      },
      {
        "ok": true,
        "channel": "HTV7"
      }
    ]
  },
  {
    "role": "user",
    "audio": "audio/train_0087/train_0087_u5.wav",
    "audio_text": "Đặt báo thức năm giờ sáng mai nha."
  },
  {
    "role": "assistant",
    "text": "Đã đặt báo thức 5 giờ sáng mai.",
    "tool_calls": [
      {
        "name": "alarm.create",
        "arguments": {
          "time": "2026-11-25T05:00:00+07:00"
        }
      }
    ],
    "tool_results": [
      {
        "ok": true,
        "id": "alm_04",
        "item": {
          "id": "alm_04",
          "repeat": "once",
          "enabled": true,
          "time": "2026-11-25T05:00:00+07:00"
        }
      }
    ]
  }
]
```

**context:**
```json
{
  "current_time": "2026-11-24T17:15:00+07:00",
  "timezone": "Asia/Ho_Chi_Minh",
  "location": {
    "lat": 10.7769,
    "lng": 106.7009
  },
  "user_profile": {
    "name": "Chị Hoa",
    "home_address": "12 Nguyễn Huệ, Quận 1, TP.HCM",
    "work_address": "Khu Công nghệ cao, TP. Thủ Đức, TP.HCM",
    "city": "TP.HCM"
  },
  "installed_apps": {
    "bill_payment": {
      "tools": [
        "bill_payment.list_bills",
        "bill_payment.pay",
        "bill_payment.schedule_autopay"
      ]
    },
    "banking": {
      "tools": [
        "banking.get_balance",
        "banking.list_transactions",
        "banking.list_beneficiaries",
        "banking.transfer",
        "banking.open_savings"
      ]
    },
    "sms": {
      "tools": [
        "sms.send",
        "sms.read_recent"
      ]
    },
    "weather": {
      "tools": [
        "weather.get_current",
        "weather.get_forecast"
      ]
    },
    "ewallet": {
      "tools": [
        "ewallet.get_balance",
        "ewallet.transfer",
        "ewallet.topup_mobile",
        "ewallet.pay_qr"
      ]
    },
    "music": {
      "tools": [
        "music.list_tracks",
        "music.play",
        "music.control",
        "music.add_to_playlist"
      ]
    },
    "tv": {
      "tools": [
        "tv.guide",
        "tv.tune",
        "tv.control",
        "tv.record"
      ]
    },
    "phone": {
      "tools": [
        "phone.call",
        "phone.recent_calls"
      ]
    },
    "contacts": {
      "tools": [
        "contacts.search",
        "contacts.get",
        "contacts.update"
      ]
    },
    "alarm": {
      "tools": [
        "alarm.list",
        "alarm.create",
        "alarm.update",
        "alarm.delete"
      ]
    },
    "gold_price": {
      "tools": [
        "gold_price.get_price"
      ]
    }
  }
}
```

## train_0274

**audio_text:** Chuyển giúp tôi Nguyễn Thị Lan đúng tiền mạng tháng này với Trần Văn Tuấn đúng tiền truyền hình tháng này từ tài khoản thanh toán, nếu không đủ cả hai thì lấy tiết kiệm.

**label.tool_calls:**
```json
[
  {
    "name": "bill_payment.list_bills",
    "arguments": {}
  },
  {
    "name": "banking.get_balance",
    "arguments": {}
  },
  {
    "name": "banking.list_beneficiaries",
    "arguments": {}
  },
  {
    "name": "banking.transfer",
    "arguments": {
      "from_account_id": "acc_01",
      "beneficiary_id": "ben_03",
      "amount": 225000
    }
  },
  {
    "name": "banking.transfer",
    "arguments": {
      "from_account_id": "acc_01",
      "beneficiary_id": "ben_01",
      "amount": 150000
    }
  }
]
```

**history:**
```json
[
  {
    "role": "user",
    "audio": "audio/train_0274/train_0274_u1.wav",
    "audio_text": "Bật đèn phòng ngủ nhỏ lên giúp tôi với."
  },
  {
    "role": "assistant",
    "text": "Đã bật đèn phòng ngủ nhỏ.",
    "tool_calls": [
      {
        "name": "smart_home.get_status",
        "arguments": {
          "room": "phòng ngủ nhỏ"
        }
      },
      {
        "name": "smart_home.light_set",
        "arguments": {
          "device_id": "light_bedroom2",
          "power": "on"
        }
      }
    ],
    "tool_results": [
      {
        "ok": true,
        "devices": [
          {
            "id": "light_bedroom2",
            "name": "đèn phòng ngủ nhỏ",
            "type": "light",
            "room": "phòng ngủ nhỏ",
            "floor": 2,
            "state": {
              "power": "off",
              "brightness": 40
            }
          }
        ]
      },
      {
        "ok": true,
        "item": {
          "id": "light_bedroom2",
          "name": "đèn phòng ngủ nhỏ",
          "type": "light",
          "room": "phòng ngủ nhỏ",
          "floor": 2,
          "state": {
            "power": "on",
            "brightness": 40
          }
        }
      }
    ]
  },
  {
    "role": "user",
    "audio": "audio/train_0274/train_0274_u2.wav",
    "audio_text": "Ờ, cảm ơn nhé, được việc quá."
  },
  {
    "role": "assistant",
    "text": "Cảm ơn bạn, cần gì cứ nói nhé."
  },
  {
    "role": "user",
    "audio": "audio/train_0274/train_0274_u3.wav",
    "audio_text": "Mai chín giờ sáng nhắc tôi lấy đồ giặt nhé."
  },
  {
    "role": "assistant",
    "text": "Được, mai 9 giờ sáng tôi sẽ nhắc bạn lấy đồ giặt.",
    "tool_calls": [
      {
        "name": "reminders.create",
        "arguments": {
          "content": "lấy đồ giặt",
          "time": "2026-11-29T09:00:00+07:00"
        }
      }
    ],
    "tool_results": [
      {
        "ok": true,
        "id": "rem_01",
        "item": {
          "id": "rem_01",
          "repeat": "once",
          "done": false,
          "content": "lấy đồ giặt",
          "time": "2026-11-29T09:00:00+07:00"
        }
      }
    ]
  },
  {
    "role": "user",
    "audio": "audio/train_0274/train_0274_u4.wav",
    "audio_text": "Ngoài trời giờ thế nào, nóng không?"
  },
  {
    "role": "assistant",
    "text": "Hiện tại Hà Nội mưa rào, khoảng 33 độ.",
    "tool_calls": [
      {
        "name": "weather.get_current",
        "arguments": {}
      }
    ],
    "tool_results": [
      {
        "ok": true,
        "current": [
          {
            "location": "Hà Nội",
            "temperature_c": 33,
            "condition": "mưa rào"
          }
        ]
      }
    ]
  }
]
```

**context:**
```json
{
  "current_time": "2026-11-28T17:40:00+07:00",
  "timezone": "Asia/Ho_Chi_Minh",
  "location": {
    "lat": 21.0285,
    "lng": 105.8542
  },
  "user_profile": {
    "name": "Bác Tư",
    "home_address": "25 Láng Hạ, Đống Đa, Hà Nội",
    "work_address": "Tòa nhà Kim Cương, Nam Từ Liêm, Hà Nội",
    "city": "Hà Nội"
  },
  "installed_apps": {
    "bill_payment": {
      "tools": [
        "bill_payment.list_bills",
        "bill_payment.pay",
        "bill_payment.schedule_autopay"
      ]
    },
    "banking": {
      "tools": [
        "banking.get_balance",
        "banking.list_transactions",
        "banking.list_beneficiaries",
        "banking.transfer",
        "banking.open_savings"
      ]
    },
    "fuel_price": {
      "tools": [
        "fuel_price.get_price"
      ]
    },
    "phone": {
      "tools": [
        "phone.call",
        "phone.recent_calls"
      ]
    },
    "ewallet": {
      "tools": [
        "ewallet.get_balance",
        "ewallet.transfer",
        "ewallet.topup_mobile",
        "ewallet.pay_qr"
      ]
    },
    "gold_price": {
      "tools": [
        "gold_price.get_price"
      ]
    },
    "sms": {
      "tools": [
        "sms.send",
        "sms.read_recent"
      ]
    },
    "reminders": {
      "tools": [
        "reminders.list",
        "reminders.create",
        "reminders.complete",
        "reminders.delete"
      ]
    },
    "weather": {
      "tools": [
        "weather.get_current",
        "weather.get_forecast"
      ]
    },
    "smart_home": {
      "tools": [
        "smart_home.get_status",
        "smart_home.light_set",
        "smart_home.fan_set",
        "smart_home.climate_set",
        "smart_home.switch_set",
        "smart_home.scene_run"
      ]
    },
    "chat_ott": {
      "tools": [
        "chat_ott.list_chats",
        "chat_ott.read_chat",
        "chat_ott.send_message",
        "chat_ott.send_location",
        "chat_ott.call"
      ]
    },
    "music": {
      "tools": [
        "music.list_tracks",
        "music.play",
        "music.control",
        "music.add_to_playlist"
      ]
    }
  }
}
```
