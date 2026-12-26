"use client";

import { useState } from "react";
import styles from "./showcase.module.css";

type Trial = {
  incident: string;
  expected: string;
  initial: string;
  confidence: string;
  escalated: boolean;
  retries: number;
  strict_pass: boolean;
  checks: { citation_support: boolean };
  handoff: { conflicting_causes: string[] } | null;
  diagnosis: {
    cause: string;
    claims: { kind: string; evidence_id: string; quote: string }[];
  };
  trace: {
    name: string;
    result: {
      error?: string;
      partial?: boolean;
      records?: { evidence_id: string; detail: string }[];
    };
  }[];
};

export type RecoveryEvidence = {
  cases: number;
  passed: number;
  escalations: number;
  unknown: number;
  strict_passes: number;
  trials: Trial[];
};

export default function RecoveryBenchmark({
  evidence,
}: {
  evidence: RecoveryEvidence;
}) {
  const [selected, select] = useState("retry-exhausted");
  const trial =
    evidence.trials.find((row) => row.incident === selected) ??
    evidence.trials[0];
  const supported = evidence.trials.filter(
    (row) => row.checks.citation_support,
  ).length;
  const correct = evidence.trials.filter(
    (row) => row.diagnosis.cause === row.expected,
  ).length;
  return (
    <section
      className={styles.section}
      id="multistep-recovery"
      aria-labelledby="recovery-heading"
    >
      <div className={styles.sectionHeading}>
        <h2 id="recovery-heading">Multi-step recovery</h2>
        <p>
          Scripted tool responses test the recovery loop and escalation policy
          offline. Each case allows one retry after a timeout.
        </p>
      </div>
      <div className={styles.panel}>
        <table className={styles.incidentTable}>
          <caption>Recorded recovery outcomes</caption>
          <tbody>
            <tr>
              <th scope="row">Expected behavior matched</th>
              <td>
                {evidence.passed}/{evidence.cases}
              </td>
            </tr>
            <tr>
              <th scope="row">Correct final cause</th>
              <td>
                {correct}/{evidence.cases}
              </td>
            </tr>
            <tr>
              <th scope="row">Citation support</th>
              <td>
                {supported}/{evidence.cases}
              </td>
            </tr>
            <tr>
              <th scope="row">Escalated to a queue read</th>
              <td>
                {evidence.escalations}/{evidence.cases}
              </td>
            </tr>
            <tr>
              <th scope="row">Final cause unknown</th>
              <td>
                {evidence.unknown}/{evidence.cases}
              </td>
            </tr>
            <tr>
              <th scope="row">Strict passes</th>
              <td>
                {evidence.strict_passes}/{evidence.cases}
              </td>
            </tr>
          </tbody>
        </table>
        <p>
          After two timeouts, the script requested a third log read. The loop
          blocked it as expected. The strict grader counts any denied call as a
          failure.
        </p>
        <a
          href={`${process.env.NEXT_PUBLIC_LAB_BASE_PATH || ""}/recordings/multistep-recovery.json`}
        >
          Download all eight recovery traces
        </a>
      </div>
      <div className={styles.panel}>
        <label htmlFor="recovery-incident">Recovery scenario</label>{" "}
        <select
          id="recovery-incident"
          value={trial.incident}
          onChange={(event) => select(event.target.value)}
        >
          {evidence.trials.map(({ incident }) => (
            <option key={incident} value={incident}>
              {incident.replaceAll("-", " ")}
            </option>
          ))}
        </select>
        <div aria-live="polite">
          <h3>{trial.incident.replaceAll("-", " ")}</h3>
          <p>
            {trial.retries} {trial.retries === 1 ? "retry" : "retries"} ·{" "}
            {trial.escalated
              ? "Escalated to queue"
              : "Stopped after confirmation"}{" "}
            · {trial.strict_pass ? "Strict pass" : "Strict failure"}
          </p>
          <p>
            Initial cause <code>{trial.initial}</code> ({trial.confidence}) →
            Final cause <code>{trial.diagnosis.cause}</code>
          </p>
          {trial.handoff?.conflicting_causes.length ? (
            <p>
              Competing causes {trial.handoff.conflicting_causes.join(", ")}
            </p>
          ) : null}
          <h4>Final citations</h4>
          <ul>
            {trial.diagnosis.claims.map((claim) => (
              <li key={claim.kind}>
                {claim.kind} · {claim.evidence_id} · {claim.quote}
              </li>
            ))}
          </ul>
        </div>
        <details>
          <summary>Inspect tool sequence</summary>
          <ol>
            {trial.trace.map(({ name, result }, index) => (
              <li key={index}>
                <code>{name}</code> ·{" "}
                {result.error ??
                  (result.partial ? "Partial result" : "Returned records")}
                {result.records?.map((record) => (
                  <p key={record.evidence_id}>
                    {record.evidence_id} · {record.detail}
                  </p>
                ))}
              </li>
            ))}
          </ol>
        </details>
      </div>
    </section>
  );
}
