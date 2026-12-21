const P = [
  { n: "Phase 1 · Pilot", t: "About 6 to 8 weeks", g: "Prove value on 2 to 3 hotels with the least integration work.", i: [["Multi-hotel login and hotel switcher", "Our own app"], ["Compset rate shop and parity check", "Google Hotels price data through a rate data API"], ["Event calendar per city", "Curated by our team, plus public holidays"], ["Reputation inbox with AI reply drafts", "Google reviews via API; OTA reviews from extranet exports"], ["Daily flash, pickup and rate change reports", "PMS export (Excel/CSV) uploaded each morning"], ["Money left on table, first version", "PMS export plus the rate history we collect from day one"]] },
  { n: "Phase 2 · Product", t: "About 8 to 10 weeks", g: "Replace uploads with integrations and give recommendations.", i: [["PMS integration: on the books, pickup, STLY", "PMS partner API"], ["Rate calendar with recommendations", "Rate shop + PMS + events"], ["Pace, forecast and budget tracking", "12 months of PMS history"], ["Group quote (displacement check)", "Forecast"], ["Channel mix with commission and GST", "PMS booking source + each hotel's contract %"], ["Monthly owner report, cancellations, compset index", "All of the above"], ["OTA content checks", "Each OTA's listing page"]] },
  { n: "Phase 3 · Automation", t: "About 10 to 12 weeks", g: "Let the system act, inside limits the owner sets.", i: [["Push rates, restrictions and inventory", "Channel manager API (STAAH, eZee, SiteMinder and others)"], ["Auto-pricing within floor and ceiling", "Phase 2 data plus owner approval rules"], ["Forecast model per hotel", "1 year or more of data per hotel"], ["Auto-post review replies on OTAs", "OTA extranet access; risk to be approved"], ["Reports on WhatsApp", "WhatsApp Business API"], ["Owner, GM and staff roles", "Our own app"]] },
];
const S = [["All hotels", "1", "Our app"], ["Today", "2", "PMS + rate shop"], ["Money left on table", "1 basic, 2 full", "PMS + rate shop history"], ["Rate calendar", "2 recommend, 3 push", "PMS + rate shop + channel manager"], ["Pace & pickup", "1 upload, 2 live", "PMS"], ["Compset & parity", "1", "Rate shop"], ["Channel mix", "2", "PMS booking source + contracts"], ["Group quote", "2", "Forecast"], ["Reports", "1 daily, 2 all", "PMS + rate shop"], ["Reputation", "1 drafts, 3 auto-post", "Google API, OTA extranets"], ["OTA content", "2", "OTA listing pages"]];
const D = ["Which PMS and channel manager do the pilot hotels use? That decides the first integration.", "Which 2 to 3 hotels join the pilot, with written permission to use their data and extranet logins.", "Budget for price data: rate shop cost per hotel per month, quoted once the provider is chosen.", "Is automated posting on MakeMyTrip acceptable, given it has no public API for this?", "What hotels pay for the product, per hotel per month."];

export default function Roadmap() {
  return (
    <>
      <div className="topbar"><span className="demo"><b>Plan</b> · how the product grows from sample data to live integrations</span><span>Timelines are rough estimates for one small team</span></div>
      <div className="head"><div><h1>Roadmap</h1><p>Three phases. Each one is usable on its own, and each one pays for the next.</p></div></div>
      <div className="grid three">
        {P.map((p) => (
          <div className="panel phase" key={p.n}>
            <h2 style={{ margin: 0 }}>{p.n}</h2>
            <span className="when">{p.t}</span>
            <p>{p.g}</p>
            <ul>{p.i.map(([a, b]) => <li key={a}>{a}<small>{b}</small></li>)}</ul>
          </div>
        ))}
      </div>
      <div className="panel">
        <h2>Every screen</h2>
        <div className="tbl-wrap">
          <table>
            <thead><tr><th>Screen</th><th className="l">Phase</th><th className="l">Data it needs</th></tr></thead>
            <tbody>{S.map((x) => <tr key={x[0]}><td>{x[0]}</td><td className="l">{x[1]}</td><td className="l">{x[2]}</td></tr>)}</tbody>
          </table>
        </div>
        <p className="note">The biggest dependency is the PMS: until it is integrated, the pilot runs on a daily Excel or CSV export.</p>
      </div>
      <div className="panel">
        <h2>Decisions needed from founders</h2>
        <ol style={{ margin: 0, paddingLeft: 18, display: "flex", flexDirection: "column", gap: 4 }}>{D.map((d) => <li key={d}>{d}</li>)}</ol>
      </div>
    </>
  );
}
