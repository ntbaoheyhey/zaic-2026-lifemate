import importlib.util,sys
print(sys.executable)
for n in ('torch','peft','transformers','kaggle','numpy'):
 s=importlib.util.find_spec(n);print(n,s.origin if s else None)
