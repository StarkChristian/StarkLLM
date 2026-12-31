// The credits of the TinyASR speech packs and their training data (backend speech_packs.CREDITS): each name links to its
// source and each licence to its text where it has one, as the licences ask (CC BY 3.0 for YODAS v3). Shown with the
// offer of a pack (PackOfferText.jsx) and under the list of packs (SpeechPacks.jsx).
export default function PackCredits({ credits }) {
  if (!credits?.length) return null;
  return (
    <bdi dir="ltr">{credits.map((c, i) => (
      <span key={c.name}>{i > 0 && ' · '}<a href={c.link} target="_blank" rel="noreferrer" title={c.by} style={{ color: 'inherit', textDecoration: 'underline' }}>{c.name}</a>
        {' '}({c.licence_link ? <a href={c.licence_link} target="_blank" rel="noreferrer" style={{ color: 'inherit' }}>{c.licence}</a> : c.licence})</span>
    ))}</bdi>
  );
}
