# Teachable Machine model goes here

In Teachable Machine: **Export Model → TensorFlow → Keras → Download my model**.
Unzip and put both files in this folder:

```
models/keras_model.h5
models/labels.txt
```

Class names should contain the bin names from `config.BINS` (plastic, paper, metal, general),
e.g. `Plastic`, `Paper`, `Metal can`, `General waste`. Names like "bottle", "can", "cardboard" are
also understood.

Needs `pip install tensorflow` (large download). No model yet? Set `CLASSIFIER=llava` in `.env`.
