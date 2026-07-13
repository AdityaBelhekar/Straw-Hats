import type { CouncilResult } from "./api";

// The "Open the Council" view (SHIP_PRD_V2 §8.6): reports, the contested
// points with their vote tallies, and the preserved dissent.
export function CouncilDetail({ result }: { result: CouncilResult }) {
  const okReports = result.reports.filter((r) => !r.error);
  const outcomes = result.votes?.outcomes ?? [];

  return (
    <div className="council-detail">
      <div className="detail-section">
        <div className="detail-head">Objective</div>
        <div className="detail-body">{result.objective.objective}</div>
        {result.objective.rubric.criteria.length > 0 && (
          <div className="rubric">
            {result.objective.rubric.criteria.map((c) => (
              <span key={c} className="tag">
                {c}
              </span>
            ))}
          </div>
        )}
      </div>

      <div className="detail-section">
        <div className="detail-head">Reports ({okReports.length})</div>
        <div className="report-grid">
          {result.reports.map((r) => (
            <div key={r.model} className={`report-card ${r.error ? "failed" : ""}`}>
              <div className="report-model">{r.model}</div>
              {r.error ? (
                <div className="report-error">unavailable</div>
              ) : (
                <>
                  <div className="report-summary">{r.summary}</div>
                  {r.findings.map((f, i) => (
                    <div key={i} className="finding">
                      <span className="conf" title="confidence">
                        {Math.round(f.confidence * 100)}%
                      </span>
                      {f.statement}
                    </div>
                  ))}
                  {r.recommendation && (
                    <div className="report-rec">→ {r.recommendation}</div>
                  )}
                </>
              )}
            </div>
          ))}
        </div>
      </div>

      {result.debate && result.debate.rounds.length > 0 && (
        <div className="detail-section">
          <div className="detail-head">
            Cross-examination
            {result.debate.converged ? " · converged" : ""}
            {result.debate.rounds.length > 1 && (
              <span className="muted"> · {result.debate.rounds.length} rounds</span>
            )}
          </div>
          {result.debate.sycophancy_flag && (
            <div className="sycophancy-note">
              ⚠ Anti-sycophancy: an early consensus collapsed under pressure —
              challenges resurfaced when the council was pushed. Treat the
              agreement as soft.
            </div>
          )}
          {result.debate.rounds.map((round, ri) => (
            <div key={ri} className="debate-round">
              {result.debate!.rounds.length > 1 && (
                <div className="round-label">Round {ri + 1}</div>
              )}
              {round
                .filter((c) => !c.error && c.challenges.length > 0)
                .map((c) => (
                  <div key={c.model} className="critique">
                    <div className="critique-model">{c.model} challenged</div>
                    {c.challenges.map((ch, ci) => (
                      <div key={ci} className="challenge">
                        <span className="conf">{Math.round(ch.confidence * 100)}%</span>
                        <span>
                          <b>{ch.claim}</b>
                          {ch.reason ? ` — ${ch.reason}` : ""}
                        </span>
                      </div>
                    ))}
                  </div>
                ))}
            </div>
          ))}
        </div>
      )}

      <div className="detail-section">
        <div className="detail-head">
          Contested points ({outcomes.length})
        </div>
        {outcomes.length === 0 && (
          <div className="detail-body muted">
            The council did not disagree — unanimous.
          </div>
        )}
        {outcomes.map((o, i) => {
          const total = o.agree_count + o.disagree_count + o.abstain_count || 1;
          return (
            <div key={i} className="contested">
              <div className="contested-claim">{o.point.statement}</div>
              <div className="tally">
                <span
                  className="seg agree"
                  style={{ width: `${(o.agree_count / total) * 100}%` }}
                />
                <span
                  className="seg disagree"
                  style={{ width: `${(o.disagree_count / total) * 100}%` }}
                />
                <span
                  className="seg abstain"
                  style={{ width: `${(o.abstain_count / total) * 100}%` }}
                />
              </div>
              <div className="tally-legend">
                <span className={`verdict ${o.consensus}`}>{o.consensus}</span>
                <span>
                  {o.agree_count} agree · {o.disagree_count} disagree ·{" "}
                  {o.abstain_count} abstain
                </span>
                {o.dissent.length > 0 && (
                  <span className="dissenters">dissent: {o.dissent.join(", ")}</span>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {result.dissent.length > 0 && (
        <div className="detail-section">
          <div className="detail-head">Minority views preserved</div>
          {result.dissent.map((d, i) => (
            <div key={i} className="detail-body muted">
              • {d}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
