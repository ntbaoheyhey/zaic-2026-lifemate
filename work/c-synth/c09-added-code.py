        if bank.get("history_references") and len(set(bank["history_references"])) < 20:
            raise ValueError("Every history-reference bank needs 20 phrasings")
        if (
            target == app + "." + ACTION[app]
            and bank.get("history_references")
            and rng.random() < 0.7
        ):
            wrapper["request"] = rng.choice(bank["history_references"]).format(**fields)
            row["meta"]["history_reference"] = (
                "first_list_item"
                if app in ("pantry", "habit_tracker")
                else "sole_result"
            )
    def test_deictic_action_uses_the_unambiguous_historical_record(self):
        paths = {
            "grocery": (["products", 0, "id"], "product_id"),
            "ecommerce": (["products", 0, "id"], "product_id"),
            "recipes": (["recipes", 0, "id"], "recipe_id"),
            "parking": (["lots", 0, "id"], "lot_id"),
            "pantry": (["items", 0, "id"], "item_id"),
            "train_bus_tickets": (["trips", 0, "id"], "trip_id"),
            "event_tickets": (["events", 0, "id"], "event_id"),
            "stocks": (["quote", "symbol"], "symbol"),
            "habit_tracker": (["habits", 0, "id"], "habit_id"),
        }
        for app, (path, argument) in paths.items():
            count = 0
            for seed in range(1900000, 1900020):
                row = self.row(app, "history_correction", seed)
                if not row["meta"].get("history_reference"):
                    continue
                count += 1
                record = row["history"][1]["tool_results"][0]
                for key in path:
                    record = record[key]
                self.assertEqual(len(row["label"]["tool_calls"]), 1)
                action = row["label"]["tool_calls"][0]
                self.assertEqual(action["arguments"][argument], record)
                self.assertNotIn(record, row["audio_text"])
                if app in ("pantry", "habit_tracker"):
                    self.assertIn("đầu", row["audio_text"])
                self.assertTrue(self.v.worker((row, "teammate"))["pass"])
            self.assertGreater(count, 0, app)

