diff --git a/scripts/c_generate_synth.py b/scripts/c_generate_synth.py
index fa2350d0..a208221a 100644
--- a/scripts/c_generate_synth.py
+++ b/scripts/c_generate_synth.py
@@ -428,0 +429,9 @@ def generate(args):
+                row = make_row(CATALOG, banks, app, sid, seed, templates)
+            if (
+                getattr(args, "executed_history", False)
+                and family == "history_correction"
+                and banks[app].get("executed_history")
+                and seed % 2 == 1
+            ):
+                from c_synth_executed_history import make_row
+
@@ -440 +449,6 @@ def generate(args):
-            if args.clarifications and family == "history_correction" and seed % 2 == 0:
+            if (
+                args.clarifications
+                and family == "history_correction"
+                and seed % 2 == 0
+                and not row["meta"].get("executed_history")
+            ):
@@ -460,0 +475 @@ def generate(args):
+                and not row["meta"].get("executed_history")
@@ -556,0 +572,5 @@ def main():
+    p.add_argument(
+        "--executed-history",
+        action="store_true",
+        help="Cancel a historical checkout or cancel and rebook a revised trip date",
+    )
diff --git a/scripts/c_synth_scenarios.py b/scripts/c_synth_scenarios.py
index 9f8f5040..5fb58db3 100644
--- a/scripts/c_synth_scenarios.py
+++ b/scripts/c_synth_scenarios.py
@@ -166,0 +167,7 @@ def banks_at(path):
+        executed = bank.get("executed_history")
+        if executed and (
+            len(set(executed.get("answers", []))) < 20
+            or not executed.get("completed_reply")
+            or not executed.get("logic_words")
+        ):
+            raise ValueError("Executed history requires twenty answers and protected logic")
