import mlx.core as mx
import unittest
mx.set_default_device(mx.cpu)
if __name__ == '__main__':
    result=unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.discover('tests'))
    raise SystemExit(not result.wasSuccessful())
