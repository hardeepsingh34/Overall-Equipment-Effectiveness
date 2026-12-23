/** colour and ink are used on LED screens. */
export const STATES = {
  running: { label: 'Running', icon: '▶', colour: '#0a7d1c', ink: '#ffffff' },
  idle: { label: 'Idle', icon: '❚❚', colour: '#fbb315', ink: '#0b0b0b' },
  stopped: { label: 'Stopped', icon: '!', colour: '#e76624', ink: '#0b0b0b' },
  breakdown: { label: 'Breakdown', icon: '✕', colour: '#c62f30', ink: '#ffffff' },
  shutdown: { label: 'Shutdown', icon: '■', colour: '#6b6b6b', ink: '#ffffff' },
  no_data: { label: 'No data', icon: '?', colour: '#333333', ink: '#efefef' },
}
