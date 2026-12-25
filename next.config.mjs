import { existsSync, readdirSync } from "node:fs";
import { PHASE_PRODUCTION_BUILD } from "next/constants.js";
export default function config(phase) {
  const test = process.env.NEXT_PUBLIC_STUDY_TEST === "1";
  if (phase === PHASE_PRODUCTION_BUILD) {
    const isolated =
      process.env.STUDY_QA_BUILD === "1" &&
      process.env.STATIC_EXPORT === "1" &&
      test;
    const fixtures =
      existsSync("public/papers") &&
      readdirSync("public/papers").some((name) => /^test-.*\.pdf$/i.test(name));
    if (!isolated && (fixtures || test))
      throw Error(
        "Production build blocked: remove public/papers/test-*.pdf and unset NEXT_PUBLIC_STUDY_TEST. Use the explicit isolated QA build for browser tests.",
      );
  }
  return {
    env: { STUDY_FIXTURES_ENABLED: test ? "1" : "0" },
    ...(process.env.STATIC_EXPORT === "1" ? { output: "export" } : {}),
  };
}
