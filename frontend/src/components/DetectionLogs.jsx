import React from "react";
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  Calendar,
  CheckCircle2,
  MapPin,
  Clock,
  ShieldAlert,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import { formatDate } from "../utils/datetime";

const DetectionLogs = ({ detectionLogs = [] }) => {
  const navigate = useNavigate();

  const getAlertClass = (level) => {
    switch (level) {
      case "CRITICAL":
        return "border-red-500/20 bg-red-500/10 text-red-600";

      case "HIGH":
        return "border-orange-500/20 bg-orange-500/10 text-orange-600";

      case "MEDIUM":
        return "border-amber-500/20 bg-amber-500/10 text-amber-600";

      default:
        return "border-emerald-500/20 bg-emerald-500/10 text-emerald-600";
    }
  };

  const getIconClass = (level) => {
    switch (level) {
      case "CRITICAL":
        return "bg-red-500/10 text-red-600";

      case "HIGH":
        return "bg-orange-500/10 text-orange-600";

      case "MEDIUM":
        return "bg-amber-500/10 text-amber-600";

      default:
        return "bg-emerald-500/10 text-emerald-600";
    }
  };

  const getAnimalClass = (animal) => {
    if (animal === "No Threat") {
      return "text-emerald-600";
    }

    if (animal === "Human intruder") {
      return "text-red-600";
    }

    return "text-slate-900";
  };

  return (
    <div className="space-y-5">

      {/* HEADER */}

      <section className="rounded-2xl border border-slate-200 bg-white">

        <div className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">

          <div className="flex items-center gap-3">

            <button
              type="button"
              onClick={() => navigate("/")}
              className="grid size-9 shrink-0 place-items-center rounded-lg border border-slate-200 bg-slate-50 text-slate-600 transition hover:border-slate-300 hover:text-slate-800"
            >
              <ArrowLeft size={16} />
            </button>

            <div className="grid size-10 place-items-center rounded-xl bg-red-500/10 text-red-600">
              <Activity size={18} />
            </div>

            <div>
              <h1 className="text-lg font-semibold text-slate-900">
                Detection log
              </h1>

              <p className="mt-1 text-sm text-slate-600">
                Every detection WildGuard has recorded, newest first.
              </p>
            </div>

          </div>

          <div className="text-right">

            <p className="text-sm text-slate-600">
              In this view
            </p>

            <p className="mt-0.5 text-xl font-semibold tabular-nums text-slate-900">
              {detectionLogs.length}
            </p>

          </div>

        </div>

      </section>


      {/* LOGS */}

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">

        <div className="border-b border-slate-200 px-4 py-3">

          <div className="flex items-center gap-2">

            <div className="grid size-8 place-items-center rounded-lg bg-emerald-500/10 text-emerald-600">
              <ShieldAlert size={15} />
            </div>

            <div>
              <h2 className="text-xs font-semibold text-slate-800">
                Records
              </h2>

              <p className="text-xs text-slate-600">
                Predictions received from the cameras
              </p>
            </div>

          </div>

        </div>


        {detectionLogs.length === 0 ? (

          <div className="flex min-h-[350px] flex-col items-center justify-center px-5 text-center">

            <div className="mb-4 grid size-14 place-items-center rounded-full bg-slate-50 text-slate-600">
              <Activity size={25} />
            </div>

            <h3 className="text-sm font-semibold text-slate-700">
              No detections yet
            </h3>

            <p className="mt-2 max-w-md text-xs leading-5 text-slate-600">
              Turn on the live monitor and start a scan. Detections land here as they happen.
            </p>

          </div>

        ) : (

          <div className="divide-y divide-slate-100">

            {detectionLogs.map((detection, index) => (

              <div
                key={detection.id || index}
                className="p-4 transition hover:bg-slate-100"
              >

                <div className="flex flex-col gap-4 lg:flex-row lg:items-center">

                  {/* ICON */}

                  <div
                    className={`grid size-10 shrink-0 place-items-center rounded-xl ${getIconClass(
                      detection.level
                    )}`}
                  >

                    {detection.animal === "No Threat" ? (
                      <CheckCircle2 size={18} />
                    ) : (
                      <AlertTriangle size={18} />
                    )}

                  </div>


                  {/* MAIN DETAILS */}

                  <div className="min-w-0 flex-1">

                    <div className="flex flex-wrap items-center gap-2">

                      <h3
                        className={`text-sm font-semibold ${getAnimalClass(
                          detection.animal
                        )}`}
                      >
                        {detection.animal ||
                          detection.species ||
                          "Unknown Wildlife"}
                      </h3>

                      <span
                        className={`rounded border px-2 py-0.5 text-2xs font-semibold ${getAlertClass(
                          detection.level
                        )}`}
                      >
                        {capitalize(detection.level || "low")}
                      </span>

                    </div>


                    <div className="mt-2 flex flex-wrap gap-x-5 gap-y-2 text-sm text-slate-600">

                      <span className="flex items-center gap-1.5">
                        <MapPin size={11} />
                        {detection.location ||
                          "Unknown Location"}
                      </span>

                      <span className="flex items-center gap-1.5">
                        <Calendar size={11} />
                        {detection.date ||
                          formatDate(detection.timestamp) ||
                          "Unknown date"}
                      </span>

                      <span className="flex items-center gap-1.5">
                        <Clock size={11} />
                        {detection.time ||
                          formatTime(detection.timestamp)}
                      </span>

                    </div>

                  </div>


                  {/* CONFIDENCE */}

                  <div className="shrink-0 rounded-lg border border-slate-200 bg-slate-50 px-4 py-2 text-center">

                    <p className="text-2xs text-slate-600">
                      Confidence
                    </p>

                    <p className="mt-1 text-sm font-semibold text-slate-800">
                      {detection.confidence || "0%"}
                    </p>

                  </div>

                </div>


                {/* CAMERA */}

                <div className="mt-3 flex flex-wrap items-center gap-4 border-t border-slate-100 pt-3 text-xs text-slate-600">

                  <span>
                    ID:{" "}
                    <span className="text-slate-600">
                      {detection.id || "—"}
                    </span>
                  </span>

                  <span>
                    Camera:{" "}
                    <span className="text-slate-600">
                      {detection.cameraName || "Web camera"}
                    </span>
                  </span>

                </div>

              </div>

            ))}

          </div>

        )}

      </section>

    </div>
  );
};


/*
|--------------------------------------------------------------------------
| DATE HELPERS
|--------------------------------------------------------------------------
*/

const capitalize = (value = "") => value.charAt(0) + value.slice(1).toLowerCase();



const formatTime = (timestamp) => {
  if (!timestamp) {
    return "Unknown time";
  }

  return new Date(timestamp).toLocaleTimeString();
};


export default DetectionLogs;