import styles from "./showcase.module.css";

type Grade = { cause_correct: boolean; passed: boolean };
type Diagnosis = {
  cause: string;
  explanation: string;
  next_check: string;
  claims: { kind: string; evidence_id: string; quote: string }[];
};
type Trial = {
  incident: string;
  model: string;
  policy: string;
  before: Diagnosis;
  after: Diagnosis;
  before_grade: Grade;
  after_grade: Grade;
  audit: { passed: boolean };
};
type Repeat = { all: { strict_pass: number; runs: number } };
type Reads = { runs: number; correct_cause: number; supported: number };
type Handoff = {
  runs: number;
  cause_correct: number;
  supported: number;
  fresh_input_tokens: number;
  estimated_fresh_usd: number;
};
export type ConflictEvidence = {
  challenge: {
    cases: number;
    passed: number;
    trials: {
      case: string;
      variant: string;
      initial_cause: string;
      checkpoints: {
        reads: number;
        expected: string;
        cause: string;
        passed: boolean;
      }[];
    }[];
  };
  replay: Trial[];
  benchmarks: {
    repeat: Record<string, Repeat>;
    reads: Record<string, Reads>;
    handoff: Record<string, Handoff>;
  };
};

function trialId(trial: Trial) {
  return `conflict-${trial.incident}-${trial.model}-${trial.policy}`;
}

export default function ConflictComparison({
  evidence,
}: {
  evidence: ConflictEvidence;
}) {
  const { replay, benchmarks, challenge } = evidence;
  return (
    <section
      id="conflict-replay"
      className={styles.section}
      aria-labelledby="conflict-heading"
    >
      <div className={styles.sectionHeading}>
        <h2 id="conflict-heading">When current evidence conflicts</h2>
        <p>
          Replay eight recorded Sol and Luna trials across two incidents. The
          candidate guard uses the same workload and deployment records. These
          revisions were generated offline without new model calls.
        </p>
      </div>
      <div className={styles.panel}>
        <table className={styles.incidentTable}>
          <caption>Conflict replay before and after the guard</caption>
          <thead>
            <tr>
              <th scope="col">Check</th>
              <th scope="col">Recorded</th>
              <th scope="col">Offline revision</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Correct cause</th>
              <td>
                {
                  replay.filter((trial) => trial.before_grade.cause_correct)
                    .length
                }
                /{replay.length}
              </td>
              <td>
                {
                  replay.filter((trial) => trial.after_grade.cause_correct)
                    .length
                }
                /{replay.length}
              </td>
            </tr>
            <tr>
              <th scope="row">Supported diagnosis</th>
              <td>
                {replay.filter((trial) => trial.before_grade.passed).length}/
                {replay.length}
              </td>
              <td>
                {replay.filter((trial) => trial.after_grade.passed).length}/
                {replay.length}
              </td>
            </tr>
          </tbody>
        </table>
        <h3>Inspect each trial</h3>
        {replay.map((trial) => (
          <details key={trialId(trial)}>
            <summary>
              {trial.incident} · {trial.model} · {trial.policy}
            </summary>
            <p>
              <a href={`#${trialId(trial)}`}>Link to this trial</a>
            </p>
            <h4 id={trialId(trial)}>
              Recorded cause · <code>{trial.before.cause}</code>
            </h4>
            <p>{trial.before.explanation}</p>
            <ul>
              {trial.before.claims.map((claim) => (
                <li key={`${claim.kind}/${claim.evidence_id}`}>
                  {claim.evidence_id} · {claim.quote}
                </li>
              ))}
            </ul>
            <h4>
              Revised cause · <code>{trial.after.cause}</code>
            </h4>
            <p>{trial.after.explanation}</p>
            <ul>
              {trial.after.claims.map((claim) => (
                <li key={`${claim.kind}/${claim.evidence_id}`}>
                  {claim.evidence_id} · {claim.quote}
                </li>
              ))}
            </ul>
            <p>{trial.after.next_check}</p>
            <p>
              Multi-record audit · {trial.audit.passed ? "Passed" : "Failed"}
            </p>
          </details>
        ))}
      </div>
      <div className={styles.panel} id="conflict-challenge">
        <h3>Conflict guard challenge suite</h3>
        <p>
          {challenge.passed}/{challenge.cases} lab-authored cases passed offline
          across ordered pairs of database, worker, and dependency faults.
        </p>
        {[...new Set(challenge.trials.map((trial) => trial.variant))].map(
          (variant) => {
            const trials = challenge.trials.filter(
              (trial) => trial.variant === variant,
            );
            return (
              <details key={variant}>
                <summary>
                  {variant.replaceAll("-", " ")} ·{" "}
                  {
                    trials.filter((trial) =>
                      trial.checkpoints.every((step) => step.passed),
                    ).length
                  }
                  /{trials.length}
                </summary>
                <ul>
                  {trials.map((trial) => (
                    <li key={trial.case}>
                      {trial.case.split("/").slice(0, 2).join(" + ")}
                      {" · "}
                      {trial.checkpoints
                        .map((step) => `${step.reads} reads: ${step.cause}`)
                        .join(" → ")}
                    </li>
                  ))}
                </ul>
              </details>
            );
          },
        )}
      </div>
      <div className={styles.panel} id="followthrough-benchmarks">
        <h3>Follow-up model benchmarks</h3>
        <p>Recorded model runs on lab-authored synthetic incidents.</p>
        <table className={styles.incidentTable}>
          <caption>
            Five repeats on each of three previously unstable incidents
          </caption>
          <thead>
            <tr>
              <th scope="col">Prompt</th>
              <th scope="col">Strict passes</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(benchmarks.repeat).map(([arm, { all }]) => (
              <tr key={arm}>
                <th scope="row">{arm}</th>
                <td>
                  {all.strict_pass}/{all.runs}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <table className={styles.incidentTable}>
          <caption>Stop, targeted, and broad reads</caption>
          <thead>
            <tr>
              <th scope="col">Model and policy</th>
              <th scope="col">Correct cause</th>
              <th scope="col">Supported</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(benchmarks.reads).map(([arm, row]) => (
              <tr key={arm}>
                <th scope="row">{arm.replace("/", " · ")}</th>
                <td>
                  {row.correct_cause}/{row.runs}
                </td>
                <td>
                  {row.supported}/{row.runs}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <table className={styles.incidentTable}>
          <caption>Restart, full handoff, and compact handoff</caption>
          <thead>
            <tr>
              <th scope="col">Policy</th>
              <th scope="col">Correct cause</th>
              <th scope="col">Supported</th>
              <th scope="col">Fresh input tokens</th>
              <th scope="col">Estimated fresh cost</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(benchmarks.handoff).map(([arm, row]) => (
              <tr key={arm}>
                <th scope="row">{arm}</th>
                <td>
                  {row.cause_correct}/{row.runs}
                </td>
                <td>
                  {row.supported}/{row.runs}
                </td>
                <td>{row.fresh_input_tokens}</td>
                <td>${row.estimated_fresh_usd.toFixed(5)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p>
          <a href="#conflict-replay">
            Inspect the recorded read failures and offline revisions
          </a>
        </p>
      </div>
    </section>
  );
}
