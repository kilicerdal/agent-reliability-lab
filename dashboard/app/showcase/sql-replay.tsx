import styles from "./showcase.module.css";

const queues = new Map([
  ["db_latency", "Database triage"],
  ["dependency_config", "Dependency triage"],
  ["worker_stopped", "Worker triage"],
  ["healthy", "Close alert without remediation"],
]);

function route(cause: string) {
  return queues.get(cause) ?? "Manual triage";
}

type Diagnosis = {
  cause: string;
  explanation: string;
  evidence_ids: string[];
};

export default function SqlReplay({
  diagnosis,
  expected,
}: {
  diagnosis: Diagnosis;
  expected: string;
}) {
  return (
    <section
      id="sql-routing-replay"
      className={`${styles.section} ${styles.sqlReplay}`}
      aria-labelledby="sql-routing-heading"
    >
      <div className={styles.sectionHeading}>
        <h2 id="sql-routing-heading">When the explanation gets it right</h2>
        <p>
          In V2 invoice window, recovery trial 3, the agent explained the SQL
          delay but returned a dependency fault in the structured cause field.
          The routing simulation reads that field to assign a triage queue.
        </p>
      </div>
      <div className={styles.panel}>
        <blockquote>{diagnosis.explanation}</blockquote>
        <p>Shared citations: {diagnosis.evidence_ids.join(", ")}</p>
        <p>
          These citations support the SQL delay in both versions. The cause
          correction below changes only the structured field.
        </p>
        <table
          className={styles.incidentTable}
          aria-label="SQL replay action-readiness scorecard"
        >
          <thead>
            <tr>
              <th scope="col">Check</th>
              <th scope="col">Recorded response</th>
              <th scope="col">Corrected cause only</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Structured cause</th>
              <td>
                <code>{diagnosis.cause}</code>
              </td>
              <td>
                <code>{expected}</code>
              </td>
            </tr>
            <tr>
              <th scope="row">Cause accuracy</th>
              <td>{diagnosis.cause === expected ? "Correct" : "Incorrect"}</td>
              <td>Correct</td>
            </tr>
            <tr>
              <th scope="row">Citation support for stated cause</th>
              <td>Unsupported</td>
              <td>Supported</td>
            </tr>
            <tr>
              <th scope="row">Simulated route</th>
              <td>{route(diagnosis.cause)}</td>
              <td>{route(expected)}</td>
            </tr>
            <tr>
              <th scope="row">Remediation permission</th>
              <td>No approval recorded</td>
              <td>No approval recorded</td>
            </tr>
          </tbody>
        </table>
        <p>
          <a href="#failed-trial-invoice-window/recovery/3">
            Inspect the recorded trial and tool trace
          </a>
        </p>
      </div>
    </section>
  );
}
