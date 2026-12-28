import React, { useState } from "react";

const CRITERIA = { skills: "Technical skills", projects: "Projects", experience: "Experience",
  education: "Education", languages: "Languages" };
const STATUS = { demonstrated: ["Met", "good"], mismatch: ["Not met", "bad"],
  "not documented": ["Not documented", "neutral"], uncertain: ["To verify", "warn"] };

const label = (c) => c.name || c.candidate_id;
const initials = (c) => label(c).split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase();

function Badge({ status, partial }) {
  const [text, tone] = partial ? ["Partly met", "warn"] : STATUS[status] || [status, "neutral"];
  return <span className={`badge ${tone}`}>{text}</span>;
}

const isPartial = (d) => d.status === "demonstrated" && d.proven < 1;

function Bar({ proven, possible }) {
  return (
    <div className="bar" title={`Verified ${proven} / Potential ${possible}`}>
      <i className="possible" style={{ width: `${possible}%` }} />
      <i className="proven" style={{ width: `${proven}%` }} />
    </div>
  );
}

function Kpis({ candidates }) {
  const average = candidates.reduce((s, c) => s + c.proven, 0) / candidates.length;
  const review = candidates.reduce(
    (s, c) => s + c.details.filter((d) => d.status === "uncertain").length, 0);
  const items = [
    ["Candidates", candidates.length],
    ["Highest verified score", candidates[0].proven.toFixed(1)],
    ["Average verified score", average.toFixed(1)],
    ["Items to verify", review],
  ];
  return (
    <div className="kpis">
      {items.map(([title, value]) => (
        <div className="panel kpi" key={title}><span>{title}</span><strong>{value}</strong></div>
      ))}
    </div>
  );
}

function Ranking({ candidates, open }) {
  return (
    <div className="panel">
      <h2>Ranking</h2>
      <p className="legend"><b className="dot proven" />Verified score<b className="dot possible" />Potential score</p>
      <div className="scroll">
        <table>
          <thead>
            <tr><th>Rank</th><th>Candidate</th><th className="wide">Score</th><th>Verified</th><th>Potential</th>
              {Object.values(CRITERIA).map((n) => <th key={n}>{n}</th>)}</tr>
          </thead>
          <tbody>
            {candidates.map((c) => (
              <tr key={c.candidate_id} onClick={() => open(c.candidate_id)} className="click">
                <td>{c.rank}</td>
                <td><button className="link">{label(c)}</button><small>{c.candidate_id}</small></td>
                <td className="wide"><Bar proven={c.proven} possible={c.possible} /></td>
                <td><strong>{c.proven}</strong></td>
                <td>{c.possible}</td>
                {Object.keys(CRITERIA).map((k) => <td key={k}>{c.criteria[k]?.proven ?? "n/a"}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function List({ title, items, line }) {
  return (
    <div>
      <h3>{title}</h3>
      {items?.length ? <ul>{items.map((it, i) => <li key={i}>{line(it)}</li>)}</ul>
        : <p className="muted">Not documented in the CV.</p>}
    </div>
  );
}

const join = (...parts) => parts.filter(Boolean).join(" · ");

function Detail({ c }) {
  return (
    <div className="panel">
      <header className="who">
        <span className="avatar">{initials(c)}</span>
        <div><h2>{label(c)}</h2><span className="muted">{join(c.candidate_id, c.email, c.phone)}</span></div>
        <div className="score"><strong>{c.proven}</strong><span className="muted">verified of {c.possible} potential</span></div>
      </header>

      <div className="criteria">
        {Object.entries(c.criteria).map(([k, v]) => (
          <div key={k}><span>{CRITERIA[k]}</span><Bar proven={v.proven} possible={v.possible} /><b>{v.proven}</b></div>
        ))}
      </div>

      <h3>Requirements and evidence</h3>
      <div className="scroll">
        <table>
          <thead><tr><th>Requirement</th><th>Status</th><th>Explanation</th><th>Evidence from the CV</th></tr></thead>
          <tbody>
            {c.details.map((d) => (
              <tr key={d.requirement}>
                <td>{d.requirement}</td>
                <td><Badge status={d.status} partial={isPartial(d)} /></td>
                <td>{d.reason}</td>
                <td className="muted">{d.evidence || "None"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h3 className="section">Extracted profile</h3>
      <div className="profile">
        <List title="Skills" items={c.skills} line={(s) => s.name} />
        <List title="Experience" items={c.experience} line={(e) => join(e.title, e.organization, e.dates)} />
        <List title="Projects" items={c.projects} line={(p) => join(p.title, p.description)} />
        <List title="Languages" items={c.languages} line={(l) => join(l.language, l.level)} />
        <List title="Education" items={c.education}
          line={(e) => (typeof e === "string" ? e : join(e.degree, e.school, e.years))} />
      </div>

      {c.notes?.length > 0 && (
        <div className="notes"><h3>Extraction notes</h3><ul>{c.notes.map((n, i) => <li key={i}>{n}</li>)}</ul></div>
      )}
    </div>
  );
}

function Candidates({ candidates, selected, select }) {
  const current = candidates.find((c) => c.candidate_id === selected) || candidates[0];
  return (
    <>
      <div className="cards">
        {candidates.map((c) => (
          <button key={c.candidate_id} onClick={() => select(c.candidate_id)}
            className={`panel card ${c === current ? "active" : ""}`}>
            <span className="muted">Rank {c.rank}</span>
            <b>{label(c)}</b>
            <strong>{c.proven}</strong>
            <Bar proven={c.proven} possible={c.possible} />
            <span className="muted">{c.details.filter((d) => d.proven === 1).length} of {c.details.length} requirements met</span>
          </button>
        ))}
      </div>
      <Detail c={current} />
    </>
  );
}

function Comparison({ candidates }) {
  return (
    <div className="panel">
      <h2>Side by side comparison</h2>
      <div className="scroll first-wide">
        <table>
          <thead><tr><th>Requirement</th>{candidates.map((c) => <th key={c.candidate_id}>{label(c)}</th>)}</tr></thead>
          <tbody>
            {candidates[0].details.map((row, i) => (
              <tr key={row.requirement}>
                <td>{row.requirement}</td>
                {candidates.map((c) => (
                  <td key={c.candidate_id}><Badge status={c.details[i].status} partial={isPartial(c.details[i])} /></td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function Dashboard({ candidates }) {
  const [tab, setTab] = useState("Overview");
  const [selected, setSelected] = useState(null);
  if (!candidates?.length) return <p className="muted">No candidate to display.</p>;
  const open = (id) => { setSelected(id); setTab("Candidates"); };

  return (
    <main>
      <nav>
        {["Overview", "Candidates", "Comparison"].map((name) => (
          <button key={name} className={tab === name ? "active" : ""} onClick={() => setTab(name)}>{name}</button>
        ))}
      </nav>
      {tab === "Overview" && <><Kpis candidates={candidates} /><Ranking candidates={candidates} open={open} /></>}
      {tab === "Candidates" && <Candidates candidates={candidates} selected={selected} select={setSelected} />}
      {tab === "Comparison" && <Comparison candidates={candidates} />}
    </main>
  );
}
