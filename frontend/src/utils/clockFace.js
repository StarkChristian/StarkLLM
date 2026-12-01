/** Where the hands of a clock stand, in degrees from 12 (local time of the PC). */
export function handAngles(date) {
  const minutes = date.getMinutes() + date.getSeconds() / 60;
  return { hour: ((date.getHours() % 12) + minutes / 60) * 30, minute: minutes * 6 };
}
