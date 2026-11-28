from ultralytics import YOLO
m = YOLO("models/best_current.pt")
m.train(data="data/ft/data.yaml", epochs=30, time=0.13, imgsz=640, batch=16, device=0, workers=6,
        lr0=0.0005, optimizer="AdamW", warmup_epochs=0, mosaic=1.0, close_mosaic=0, patience=100,
        project="runs", name="ft_phone_neg", exist_ok=True, plots=True, verbose=False, amp=True)
