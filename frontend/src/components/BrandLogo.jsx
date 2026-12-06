// The StarkLLM mark with its thin edge: light on dark themes, dark on light themes. The edge is part of the drawing
// (public/logo-f-*.svg, made by scripts/logo-variants.mjs). Both drawings are on the page and a11y.css shows the one
// for the theme (.logo-on-dark / .logo-on-light), so a change of theme needs no script.
// small: the 40 px mark of the sidebar, with a stronger edge and a sharp line at the crossings.
export default function BrandLogo({ small = false, alt = '', className = '', style }) {
  const file = small ? '/logo-f-small' : '/logo-f';
  return (
    <>
      <img src={`${file}-on-dark.svg`} alt={alt} className={`${className} logo-on-dark`} style={style} draggable={false} />
      <img src={`${file}-on-light.svg`} alt={alt} className={`${className} logo-on-light`} style={style} draggable={false} />
    </>
  );
}
