import React from 'react';
import {AbsoluteFill, Composition, interpolate, registerRoot, useCurrentFrame} from 'remotion';

// A silent insert. Transparent pixels allow the main edit to remain visible.
function Accent({color}) {
  const frame = useCurrentFrame();
  const x = interpolate(frame, [0, 11], [64, 192], {extrapolateRight: 'clamp'});
  return <AbsoluteFill style={{background: 'transparent'}}>
    <div style={{position: 'absolute', width: 40, height: 40, top: 70, left: x, background: color}} />
  </AbsoluteFill>;
}

function Compositions() {
  return <Composition id="Accent" component={Accent} width={320} height={180}
    durationInFrames={12} fps={30} defaultProps={{color: '#ff9c68'}} />;
}

registerRoot(Compositions);
