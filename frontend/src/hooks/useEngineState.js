import { useEffect, useState } from 'react';

// The desktop app's engine watch (desktop/engine-back.js): 'restarting' while it starts the engine again after it ended
// or hung, else 'running'. In a browser without the desktop app it is always 'running'.
export function useEngineState() {
  const [state, setState] = useState('running');
  useEffect(() => {
    const desk = typeof window !== 'undefined' ? window.starkllmDesktop : null;
    if (!desk || typeof desk.onEngineState !== 'function') return undefined;
    return desk.onEngineState((s) => setState(s === 'restarting' ? 'restarting' : 'running'));
  }, []);
  return state;
}
