// const { onEdit } = useSteady({ onEdit }): handlers that do not make a memoised component draw again (utils/steady.js).
import { useRef } from 'react';
import { steadyHandlers } from '../utils/steady';

export function useSteady(handlers) {
  const keep = useRef(null);
  if (!keep.current) keep.current = steadyHandlers();
  return keep.current(handlers);
}
