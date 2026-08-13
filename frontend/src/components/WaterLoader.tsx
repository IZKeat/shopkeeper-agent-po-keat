/**
 * Water-droplet loading spinner
 * A stream arc spins counterclockwise, one full lap fast then one full lap
 * slow. Droplets trail off its tail on their own lag rotation: during the
 * fast lap they can't keep up and drift further back; during the slow lap
 * they close the gap again. Droplets further down the trail lag more.
 */
const DROP_ANCHOR = { cx: 37.6, cy: 88 };

export function WaterLoader({ size = 72 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 100 100"
      className="water-loader"
      role="status"
      aria-label="Running"
    >
      <circle cx="50" cy="50" r="40" fill="none" strokeWidth="6" className="water-loader-track" />
      <g className="water-loader-rotor">
        <circle
          cx="50"
          cy="50"
          r="40"
          fill="none"
          strokeWidth="6"
          strokeLinecap="round"
          pathLength={100}
          className="water-loader-arc"
        />
        <g className="water-loader-drop-holder water-loader-drop-holder-a">
          <circle {...DROP_ANCHOR} r="3.2" className="water-loader-drop water-loader-drop-a" />
        </g>
        <g className="water-loader-drop-holder water-loader-drop-holder-b">
          <circle {...DROP_ANCHOR} r="2.5" className="water-loader-drop water-loader-drop-b" />
        </g>
        <g className="water-loader-drop-holder water-loader-drop-holder-c">
          <circle {...DROP_ANCHOR} r="1.9" className="water-loader-drop water-loader-drop-c" />
        </g>
      </g>
    </svg>
  );
}
