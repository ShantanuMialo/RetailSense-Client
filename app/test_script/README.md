for proper working on windows::::

1. in `web_api.py` file change the

`torchreid_obj = torchreid_person_types.Person( "./frozen_models/yolo11n.pt", './frozen_models/osnet_ain_x1_0_imagenet.onnx')` ---> `torchreid_obj = torchreid_person_types.Person( "./app/frozen_models/yolo11n.pt", './app/frozen_models/osnet_ain_x1_0_imagenet.onnx')`

2. in `requirements.txt` file remove `torchreid==1.0.0` and `onnxruntime-gpu==1.19.2` to `onnxruntime==1.19.2`

3. create env and activate env(.\venv\Scripts\activate ), then python .\app\main.py
