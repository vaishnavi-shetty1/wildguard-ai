import { ShieldCheck } from "lucide-react";

const AuthLayout = ({ children, title, description }) => {
  return (
    <div className="h-screen overflow-hidden bg-[radial-gradient(circle_at_top_left,rgba(52,211,153,.18),transparent_30%),linear-gradient(135deg,#f8fafc_0%,#eef7f2_45%,#f1f5f9_100%)] p-4 sm:p-6 ">

      <div className="mx-auto grid h-full max-h-190 w-full max-w-270 overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-[0_30px_80px_rgba(15,23,42,.12)] md:grid-cols-[1.15fr_.85fr] mt-10">

        {/* LEFT BRANDING PANEL */}

        <div className="hidden flex-col justify-center gap-7 bg-[linear-gradient(160deg,#ffffff_0%,#ecfdf5_100%)] px-8 py-10 md:flex md:px-10 lg:px-12">

          {/* Logo */}

          <div className="grid size-16 place-items-center rounded-[18px] bg-linear-to-br from-[#6fe3a8] to-[#2ed5a4] text-[#07231d] shadow-[0_16px_36px_rgba(46,213,164,.3)]">

            <ShieldCheck size={30} />

          </div>

          {/* Branding */}

          <div>

            <h1 className="max-w-105 text-[clamp(2.2rem,4vw,3.5rem)] font-semibold leading-[1.05] tracking-[-.04em] text-slate-900">
              WildGuard{" "} <span className="text-emerald-600"> AI </span>
            </h1>

            <p className="mt-4 max-w-107.5 leading-[1.7] text-slate-600">
              Keeping an eye on wildlife near the places people live and work.
            </p>

          </div>

        </div>

        {/* RIGHT AUTH PANEL */}

        <div className="flex min-h-0 flex-col justify-center overflow-hidden bg-white px-5 py-6 sm:px-8 md:px-9 lg:px-10">

          <div className="mb-5 shrink-0">

            <h2 className="mb-2 text-[clamp(1.9rem,2vw,2.5rem)] font-semibold tracking-[-.04em] text-slate-900">
              {title}
            </h2>

            <p className="leading-[1.6] text-slate-600">
              {description}
            </p>
          </div>

          {/* Page-specific form */}
          {children}
        </div>
      </div>
    </div>
  );
};


const Feature = ({ title, description,}) => {
  return (
    <div className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3.5">
      <strong className="block text-sm text-slate-900">{title}</strong>
      <span className="mt-1 block text-xs leading-5 text-slate-600"> {description}</span>
    </div>
  );
};

export default AuthLayout;