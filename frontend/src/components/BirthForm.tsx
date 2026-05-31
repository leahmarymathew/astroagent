import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import type { BirthDetails } from "../types";

const schema = z.object({
  date: z
    .string()
    .min(1, "Birth date is required")
    .refine(
      (val) => new Date(val) <= new Date(),
      "Birth date cannot be in the future",
    ),
  time: z.string().optional().default("12:00"),
  place: z.string().min(1, "Place of birth is required").max(200),
});

type FormValues = z.infer<typeof schema>;

interface Props {
  onSubmit: (details: BirthDetails) => void;
}

export default function BirthForm({ onSubmit }: Props) {
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  const onValid = (values: FormValues) => {
    onSubmit({
      date: values.date,
      time: values.time || "12:00",
      place: values.place,
    });
  };

  return (
    <div
      className="min-h-screen flex items-center justify-center p-4"
      style={{ background: "#0f0f1a" }}
    >
      {/* Subtle star field background */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden" aria-hidden>
        {[...Array(30)].map((_, i) => (
          <span
            key={i}
            className="absolute text-[#c9a84c] opacity-10 select-none"
            style={{
              left: `${(i * 37 + 11) % 97}%`,
              top: `${(i * 53 + 7) % 91}%`,
              fontSize: `${6 + (i % 4) * 2}px`,
              animationDelay: `${(i * 0.4) % 5}s`,
            }}
          >
            ✦
          </span>
        ))}
      </div>

      <div className="relative w-full max-w-sm rounded-2xl border border-[#c9a84c]/25 bg-[#13132a] p-8 shadow-2xl">
        {/* Header */}
        <div className="mb-7 text-center">
          <p className="text-2xl font-semibold text-[#c9a84c] tracking-wide mb-1">
            ✦ Your Birth Details
          </p>
          <p className="text-xs text-slate-500">Begin your reading with Aradhana</p>
        </div>

        <form onSubmit={handleSubmit(onValid)} noValidate className="space-y-5">
          {/* Date */}
          <div>
            <label
              htmlFor="date"
              className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1.5"
            >
              Date of Birth
            </label>
            <input
              id="date"
              type="date"
              {...register("date")}
              className="w-full rounded-lg border border-[#7c6fa0]/30 bg-[#0f0f1a] px-4 py-2.5 text-sm text-white focus:border-[#c9a84c]/60 focus:outline-none focus:ring-1 focus:ring-[#c9a84c]/20 transition-colors [color-scheme:dark]"
            />
            {errors.date && (
              <p className="mt-1 text-xs text-red-400">{errors.date.message}</p>
            )}
          </div>

          {/* Time */}
          <div>
            <label
              htmlFor="time"
              className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1.5"
            >
              Time of Birth{" "}
              <span className="normal-case font-normal text-slate-600">
                — optional, improves accuracy
              </span>
            </label>
            <input
              id="time"
              type="time"
              {...register("time")}
              className="w-full rounded-lg border border-[#7c6fa0]/30 bg-[#0f0f1a] px-4 py-2.5 text-sm text-white focus:border-[#c9a84c]/60 focus:outline-none focus:ring-1 focus:ring-[#c9a84c]/20 transition-colors [color-scheme:dark]"
            />
          </div>

          {/* Place */}
          <div>
            <label
              htmlFor="place"
              className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1.5"
            >
              Place of Birth
            </label>
            <input
              id="place"
              type="text"
              placeholder="e.g. Mumbai, India"
              {...register("place")}
              className="w-full rounded-lg border border-[#7c6fa0]/30 bg-[#0f0f1a] px-4 py-2.5 text-sm text-white placeholder-slate-700 focus:border-[#c9a84c]/60 focus:outline-none focus:ring-1 focus:ring-[#c9a84c]/20 transition-colors"
            />
            {errors.place && (
              <p className="mt-1 text-xs text-red-400">{errors.place.message}</p>
            )}
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="mt-1 w-full rounded-xl bg-[#c9a84c] px-6 py-3 text-sm font-semibold text-[#0f0f1a] hover:bg-[#d4b86a] active:bg-[#b89540] disabled:opacity-50 transition-colors shadow-lg shadow-[#c9a84c]/10"
          >
            Begin Reading
          </button>
        </form>

        <p className="mt-5 text-center text-[11px] leading-relaxed text-slate-600">
          Your birth details are used only to compute your chart and are not
          stored on any server.
        </p>
      </div>
    </div>
  );
}
