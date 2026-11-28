import React, {
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";

import {
  Camera,
  CameraOff,
  Scan,
  AlertTriangle,
  CheckCircle2,
  Loader2,
  Cloud,
  Cpu,
} from "lucide-react";

import { predictWildlife, getModelInfo, resetDetectionState } from "../utils/wildlifeDetection";
import { useRoboflowStream } from "../hooks/useRoboflowStream";

const SPECIES_COLORS = {
    elephant: "#f59e0b",
    tiger: "#ef4444",
    leopard: "#8b5cf6",
    bear: "#a16207",
    zebra: "#06b6d4",
    giraffe: "#84cc16",
    horse: "#a78bfa",
    sheep: "#e2e8f0",
    cow: "#f97316",
    bird: "#14b8a6",
    cat: "#f43f5e",
    dog: "#3b82f6",
  };

const LiveMonitor = ({
  currentUser,
  cameraState,
  setCameraState,
  onPrediction,
}) => {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);

  const predictionRef = useRef(null);

  const [isScanning, setIsScanning] =
    useState(false);

  const [prediction, setPrediction] =
    useState(null);

  const [cameraError, setCameraError] =
    useState("");

  /*
   * Why the last scan produced nothing. Without this a failed inference
   * request looked identical to a frame with no animal in it, so the panel
   * just said "nothing in frame yet" no matter what went wrong.
   */
  const [scanError, setScanError] =
    useState("");

  /*
   * Inference provider.
   *
   * "local" polls the backend YOLO checkpoint on an interval;
   * "roboflow" holds one WebRTC session open against a Roboflow
   * Workflow and receives the annotated stream plus per-frame
   * predictions. Both feed the same prediction contract.
   */

  const [provider, setProvider] =
    useState("local");

  const isCloudProvider = provider === "roboflow";

  /*
   * Cloud predictions arrive pre-annotated, so the local overlay would
   * draw a second set of boxes on top of the workflow's.
   */

  const showLocalOverlay = !isCloudProvider;

  /*
   * Which checkpoint the backend actually loaded, and which of the target
   * species it cannot emit. A checkpoint that lacks `tiger`/`leopard`
   * reports nothing for those animals, which otherwise looks identical to
   * "no animal in frame".
   */
  const [modelInfo, setModelInfo] =
    useState(null);

  const scanIntervalRef = useRef(null);
  /*
   * Inference is a blocking backend call (hundreds of ms warm, several
   * seconds on the first request while the checkpoint loads). Without this
   * guard the 3s interval fires while the previous scan is still running,
   * so requests queue up and an older frame can resolve after a newer one.
   */
  const scanInFlightRef = useRef(false);

  /*
   * Roboflow WebRTC session.
   *
   * Enabled only while cloud scanning is on and the camera is live.
   * The hook reuses the camera MediaStream already owned by
   * cameraState, so the camera is never opened twice, and swaps the
   * <video> source to the annotated stream Roboflow sends back.
   */

  const handleCloudPrediction = useCallback(
    (result) => {
      /*
       * An empty frame clears the card, exactly like local polling:
       * the panel must never keep showing an animal that has left.
       */

      if (!result) {
        setPrediction(null);
        return;
      }

      setPrediction(result);

      /*
       * Send prediction to HomePage, which turns it into a
       * WildGuard notification.
       */

      if (onPrediction) {
        onPrediction(result);
      }
    },
    [onPrediction],
  );

  const handleCloudRemoteStream = useCallback(
    (remoteStream) => {
      const video = videoRef.current;

      if (!video) return;

      video.srcObject = remoteStream;
      video.play().catch(() => {});
    },
    [],
  );

  const roboflow = useRoboflowStream({
    enabled:
      isCloudProvider &&
      isScanning &&
      Boolean(cameraState?.isActive),
    source: cameraState?.stream || null,
    onPrediction: handleCloudPrediction,
    onRemoteStream: handleCloudRemoteStream,
  });

  const roboflowSupported = roboflow.supported;

  // --------------------------------------------------
  // BOUNDING-BOX OVERLAY
  // --------------------------------------------------

  const drawDetections = useCallback(() => {
    const canvas = canvasRef.current;
    const video = videoRef.current;
    if (!canvas) return;

    const rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return;

    if (canvas.width !== Math.round(rect.width)) {
      canvas.width = Math.round(rect.width);
    }
    if (canvas.height !== Math.round(rect.height)) {
      canvas.height = Math.round(rect.height);
    }

    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const result = predictionRef.current;
    const detections = result?.allDetections || [];
    if (!detections.length) return;

    const srcW =
      result.imageWidth ||
      video?.videoWidth ||
      canvas.width;
    const srcH =
      result.imageHeight ||
      video?.videoHeight ||
      canvas.height;
    const scaleX = canvas.width / srcW;
    const scaleY = canvas.height / srcH;

    ctx.lineWidth = 3;
    ctx.font = "bold 13px ui-monospace, monospace";

    detections.forEach((d) => {
      const [x1, y1, x2, y2] = d.bbox || [];
      if (typeof x1 !== "number") return;

      const color =
        SPECIES_COLORS[d.species] || "#22c55e";
      const px1 = x1 * scaleX;
      const py1 = y1 * scaleY;
      const pw = (x2 - x1) * scaleX;
      const ph = (y2 - y1) * scaleY;

      ctx.strokeStyle = color;
      ctx.strokeRect(px1, py1, pw, ph);

      const label = `${d.label || d.species} ${Math.round(
        d.confidence * 100
      )}%`;
      const labelWidth = ctx.measureText(label).width;
      const labelY = Math.max(0, py1 - 20);

      ctx.fillStyle = color;
      ctx.fillRect(px1, labelY, labelWidth + 10, 18);
      ctx.fillStyle = "#020617";
      ctx.fillText(label, px1 + 5, labelY + 13);
    });
  }, []);

  // --------------------------------------------------
  // START CAMERA
  // --------------------------------------------------

  const startCamera = async () => {
    try {
      setCameraError("");

      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error(
          "Camera access is not supported by this browser."
        );
      }

      const stream =
        await navigator.mediaDevices.getUserMedia({
          video: {
            width: {
              ideal: 1280,
            },
            height: {
              ideal: 720,
            },
            facingMode: "environment",
          },
          audio: false,
        });

      if (videoRef.current) {
        videoRef.current.srcObject =
          stream;

        await videoRef.current.play();
      }

      setCameraState({
        isActive: true,
        stream,
        cameraName:
          "Laptop Camera",
        error: "",
      });
    } catch (error) {
      console.error(
        "Camera error:",
        error
      );

      setCameraError(
        error.message ||
          "Unable to access camera."
      );

      setCameraState({
        isActive: false,
        stream: null,
        cameraName: "",
        error:
          error.message ||
          "Camera unavailable",
      });
    }
  };

  // --------------------------------------------------
  // STOP CAMERA
  // --------------------------------------------------

  const stopCamera = () => {
    if (cameraState?.stream) {
      cameraState.stream
        .getTracks()
        .forEach((track) =>
          track.stop()
        );
    }

    if (videoRef.current) {
      videoRef.current.srcObject =
        null;
    }

    setCameraState({
      isActive: false,
      stream: null,
      cameraName: "",
      error: "",
    });

    setIsScanning(false);
    setPrediction(null);
  };

  // --------------------------------------------------
  // AI SCAN
  // --------------------------------------------------

  const runPrediction = async () => {
    if (
      !videoRef.current ||
      !cameraState?.isActive
    ) {
      return;
    }

    // Skip this tick if the previous inference has not returned yet.
    if (scanInFlightRef.current) {
      return;
    }

    scanInFlightRef.current = true;

    try {
      const result =
        await predictWildlife(
          videoRef.current
        );

      // The request went through, so any earlier transport error is stale.
      setScanError("");

      if (!result) {
        // No animal in this frame: clear the previous detection so the
        // card and bounding boxes never outlive what the model sees.
        setPrediction(null);
        return;
      }

      setPrediction(result);

      /*
       * Send prediction to HomePage.
       *
       * HomePage will convert this into
       * a WildGuard notification.
       */

      if (onPrediction) {
        onPrediction(result);
      }
    } catch (error) {
      console.error(
        "AI prediction error:",
        error
      );

      setScanError(
        error?.message ||
          "Inference request failed."
      );
    } finally {
      scanInFlightRef.current = false;
    }
  };

  // --------------------------------------------------
  // START / STOP SCANNING
  // --------------------------------------------------

  const toggleScanning = () => {
    if (isScanning) {
      setIsScanning(false);

      if (scanIntervalRef.current) {
        clearInterval(
          scanIntervalRef.current
        );

        scanIntervalRef.current =
          null;
      }

      // Reset consecutive-frame state so the next scan starts clean.
      resetDetectionState();

      // Scanning stopped: nothing is being verified any more.
      setPrediction(null);

      return;
    }

    if (!cameraState?.isActive) {
      return;
    }

    setIsScanning(true);
    setScanError("");
    // Always start a fresh confirmation window.
    resetDetectionState();


    /*
     * Cloud inference needs no polling: the WebRTC session started by
     * useRoboflowStream pushes predictions as frames are processed.
     */

    if (isCloudProvider) {
      return;
    }

    /*
     * Poll fast; scanInFlightRef skips ticks while a request is still
     * pending, so scans run back-to-back without piling up.
     */

    runPrediction();

    scanIntervalRef.current =
      setInterval(() => {
        runPrediction();
      }, 400);
  };

  // --------------------------------------------------
  // LOADED CHECKPOINT INFO
  // --------------------------------------------------

  useEffect(() => {
    let cancelled = false;

    getModelInfo().then((info) => {
      if (!cancelled) {
        setModelInfo(info);
      }
    });

    return () => {
      cancelled = true;
    };
  }, []);

  // --------------------------------------------------
  // CLEANUP
  // --------------------------------------------------

  useEffect(() => {
    return () => {
      if (scanIntervalRef.current) {
        clearInterval(
          scanIntervalRef.current
        );
      }
    };
  }, []);

  /*
   * Switching providers must not leave a stale session or a live
   * interval behind, and the local preview has to come back when the
   * cloud stream stops owning the <video> element.
   */

  useEffect(() => {
    if (isCloudProvider) {
      if (scanIntervalRef.current) {
        clearInterval(scanIntervalRef.current);
        scanIntervalRef.current = null;
      }
      return;
    }

    setIsScanning(false);
    setPrediction(null);

    const video = videoRef.current;
    if (video && cameraState?.stream) {
      video.srcObject = cameraState.stream;
      video.play().catch(() => {});
    }
    // Runs on provider switches only; the stream itself is handled below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isCloudProvider]);

  // --------------------------------------------------
  // CONNECT EXISTING STREAM
  // --------------------------------------------------

  useEffect(() => {
    if (
      isCloudProvider ||
      !videoRef.current ||
      !cameraState?.stream
    ) {
      return;
    }

    videoRef.current.srcObject =
      cameraState.stream;

    videoRef.current
      .play()
      .catch(() => {});
  }, [cameraState?.stream, isCloudProvider]);

  // --------------------------------------------------
  // DRAW / CLEAR BOUNDING BOXES
  // --------------------------------------------------

  useEffect(() => {
    predictionRef.current = prediction;

    if (!showLocalOverlay) {
      const canvas = canvasRef.current;
      canvas?.getContext("2d")?.clearRect(
        0,
        0,
        canvas.width,
        canvas.height,
      );
      return;
    }

    drawDetections();
  }, [prediction, drawDetections, showLocalOverlay]);

  useEffect(() => {
    const onResize = () => drawDetections();
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
    };
  }, [drawDetections]);

  return (
    <section className="space-y-5">

      {/* HEADER */}

      <div>
        <div className="flex items-center gap-2">
          <div className="grid size-10 place-items-center rounded-xl border border-emerald-500/20 bg-emerald-500/10 text-emerald-600">
            <Scan size={20} />
          </div>

          <div>
            <h2 className="text-xl font-semibold text-slate-900">
              Live monitor
            </h2>

            <p className="text-xs text-slate-600">
              Point your camera at a trail and WildGuard will label whatever walks past.
            </p>
          </div>
        </div>
      </div>

      {/* CAMERA */}

      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl">

        <div className="relative aspect-video bg-black">

          <video
            ref={videoRef}
            autoPlay
            muted
            playsInline
            className="h-full w-full object-cover"
          />

          {/* YOLO bounding boxes */}
          {showLocalOverlay && (
            <canvas
              ref={canvasRef}
              className="pointer-events-none absolute inset-0 h-full w-full"
            />
          )}

          {!cameraState?.isActive && (
            <div className="absolute inset-0 flex flex-col items-center justify-center bg-white">

              <CameraOff
                size={45}
                className="mb-4 text-slate-600"
              />

              <p className="mb-4 text-sm text-slate-600">
                Your camera is off
              </p>

              <button
                type="button"
                onClick={startCamera}
                className="flex items-center gap-2 rounded-xl bg-emerald-500 px-5 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-emerald-400"
              >
                <Camera size={17} />
                Turn on camera
              </button>

            </div>
          )}

          {/* CAMERA STATUS */}

          {cameraState?.isActive && (
            <div className="absolute left-3 top-3 flex items-center gap-2 rounded-lg border border-emerald-500/20 bg-white/90 px-3 py-2 backdrop-blur">

              <span className="size-2 rounded-full bg-emerald-400" />

              <span className="text-sm font-medium text-emerald-600">
                Live
              </span>

            </div>
          )}

        </div>

        {/* CAMERA CONTROLS */}

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 p-4">

          <div>
            <p className="text-xs font-semibold text-slate-800">
              {cameraState?.cameraName ||
                "No camera connected"}
            </p>

            <p className="text-sm text-slate-600">
              {isScanning
                ? isCloudProvider
                  ? roboflow.status === "streaming"
                    ? "Streaming from Roboflow"
                    : "Connecting to Roboflow…"
                  : "Scanning the feed"
                : "Scan paused"}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">

            {/* INFERENCE PROVIDER */}

            {cameraState?.isActive && roboflowSupported && (
              <div className="flex items-center rounded-lg border border-slate-200 bg-slate-50 p-1">
                {[
                  {
                    id: "local",
                    label: "Local YOLO",
                    icon: Cpu,
                  },
                  {
                    id: "roboflow",
                    label: "Roboflow",
                    icon: Cloud,
                  },
                ].map((option) => {
                  const isActiveProvider =
                    provider === option.id;
                  const Icon = option.icon;

                  return (
                    <button
                      key={option.id}
                      type="button"
                      onClick={() =>
                        setProvider(option.id)
                      }
                      aria-pressed={
                        isActiveProvider
                      }
                      className={`flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-semibold transition ${
                        isActiveProvider
                          ? "bg-emerald-500 text-emerald-950"
                          : "text-slate-600 hover:text-slate-800"
                      }`}
                    >
                      <Icon size={13} />
                      {option.label}
                    </button>
                  );
                })}
              </div>
            )}

            {cameraState?.isActive && (
              <button
                type="button"
                onClick={
                  toggleScanning
                }
                className={`flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold transition ${
                  isScanning
                    ? "bg-red-500/10 text-red-600 border border-red-500/20"
                    : "bg-emerald-500 text-slate-950"
                }`}
              >
                {isScanning ? (
                  <>
                    <Scan size={15} />
                    Stop scan
                  </>
                ) : (
                  <>
                    <Scan size={15} />
                    Start scan
                  </>
                )}
              </button>
            )}

            {cameraState?.isActive && (
              <button
                type="button"
                onClick={stopCamera}
                className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100"
              >
                Turn off camera
              </button>
            )}

          </div>

        </div>
      </div>

      {/* CAMERA ERROR */}

      {(cameraError ||
        cameraState?.error) && (
        <div className="flex items-center gap-3 rounded-xl border border-red-500/20 bg-red-500/5 p-4">

          <AlertTriangle
            size={18}
            className="shrink-0 text-red-600"
          />

          <p className="text-xs text-red-600">
            {cameraError ||
              cameraState.error}
          </p>

        </div>
      )}

      {/* INFERENCE ERROR */}

      {scanError && (
        <div className="flex items-start gap-3 rounded-xl border border-red-500/20 bg-red-500/5 p-4">

          <AlertTriangle
            size={18}
            className="mt-0.5 shrink-0 text-red-600"
          />

          <div className="min-w-0">
            <p className="text-xs font-semibold text-red-600">
              Inference failed — nothing is being scanned
            </p>

            <p className="mt-1 text-sm leading-4 text-red-700/70">
              {scanError}
            </p>
          </div>

        </div>
      )}

      {/* ROBOFLOW STREAM ERROR */}

      {roboflow.error && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-500/20 bg-amber-500/5 p-4">

          <Cloud
            size={18}
            className="mt-0.5 shrink-0 text-amber-600"
          />

          <div className="min-w-0">
            <p className="text-xs font-semibold text-amber-700">
              Roboflow stream stopped
            </p>

            <p className="mt-1 text-sm leading-4 text-amber-700/70">
              {roboflow.error}
            </p>
          </div>
        </div>
      )}

      {/* MODEL CAPABILITY WARNING */}

      {!isCloudProvider &&
        modelInfo &&
        modelInfo.missing_target_species
          .length > 0 && (
          <div className="flex items-start gap-3 rounded-xl border border-amber-500/20 bg-amber-500/5 p-4">
            <AlertTriangle
              size={18}
              className="mt-0.5 shrink-0 text-amber-600"
            />

            <div className="min-w-0">
              <p className="text-xs font-semibold text-amber-700">
                Loaded checkpoint cannot detect{" "}
                {modelInfo.missing_target_species.join(", ")}
              </p>

              <p className="mt-1 text-sm leading-4 text-amber-700/70">
                {modelInfo.model} (
                {modelInfo.num_classes} classes) has no
                label for{" "}
                {modelInfo.missing_target_species.join(
                  " or "
                )}
                , so those animals will not be reported. Set{" "}
                <code className="font-mono">
                  WILDLIFE_MODEL_PATH
                </code>{" "}
                to a checkpoint trained on elephant, tiger and
                leopard to cover all three.
              </p>
            </div>
          </div>
        )}

      {/* AI PREDICTION */}

      <div className="rounded-2xl border border-slate-200 bg-white p-5">

        <div className="mb-4 flex items-center justify-between">

          <div>
            <h3 className="text-sm font-semibold text-slate-900">
              Latest detection
            </h3>

            <p className="text-sm text-slate-600">
              What the last frame contained
            </p>
          </div>

          {isScanning && (
            <div className="flex items-center gap-2 text-emerald-600">

              <Loader2
                size={14}
                className="animate-spin"
              />

              <span className="text-sm font-medium">
                Scanning
              </span>

            </div>
          )}

        </div>

        {prediction ? (
          <div className="flex items-center justify-between rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4">

            <div className="flex items-center gap-3">

              <div className="grid size-10 place-items-center rounded-xl bg-emerald-500/10 text-emerald-600">
                <CheckCircle2 size={21} />
              </div>

              <div>
                <p className="text-lg font-semibold text-slate-900">
                  {prediction.species}
                </p>

                <p className="text-xs text-slate-600">
                  {Math.round(prediction.confidence * 100)}% confident
                </p>
              </div>

            </div>

            <div
              className={`rounded-lg px-3 py-1.5 text-sm font-semibold ${
                prediction.threatLevel ===
                "HIGH"
                  ? "bg-red-500/10 text-red-600"
                  : prediction.threatLevel ===
                    "MEDIUM"
                  ? "bg-amber-500/10 text-amber-600"
                  : "bg-emerald-500/10 text-emerald-600"
              }`}
            >
              {capitalize(prediction.threatLevel)}
            </div>

          </div>
        ) : (
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-6 text-center">

            <Scan
              size={24}
              className="mx-auto mb-2 text-slate-600"
            />

            <p className="text-xs text-slate-600">
              Nothing in frame yet. Detections show up here while you scan.
            </p>

          </div>
        )}

      </div>

    </section>
  );
};

const capitalize = (value = "") => value.charAt(0) + value.slice(1).toLowerCase();

export default LiveMonitor;