const PATHS = {
  chat: 'M4 5h16v11H9l-5 4z', home: 'M3 11l9-7 9 7M5 10v10h5v-6h4v6h5V10',
  game: 'M7 7h10a5 5 0 015 5v2a3 3 0 01-5.500 1.600L15 14H9l-1.500 1.600A3 3 0 012 14v-2a5 5 0 015-5zm0 2v4m-2-2h4m7 0h.100m2 1h.100',
  settings: 'M4 7h10m4 0h2M4 17h2m4 0h10M16 5v4M8 15v4', browse: 'M4 10h16l-1-5H5zm1 0v9h14v-9M10 19v-5h4v5', orders: 'M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6',
  profile: 'M12 12a4 4 0 100-8 4 4 0 000 8zm-7 8c1-4 4-5 7-5s6 1 7 5', bag: 'M5 8h14l-1 12H6zM9 8V6a3 3 0 016 0v2',
  send: 'M4 12l16-8-6 16-2-6z', eye: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zm10 3a3 3 0 100-6 3 3 0 000 6z',
  eyeoff: 'M3 3l18 18M10 6c7-2 12 6 12 6l-3 3.500M6 7c-2.500 2-4 5-4 5s4 7 10 7l3-.500', close: 'M6 6l12 12M18 6L6 18',
  check: 'M5 12l5 5 9-10', star: 'M12 3l2.700 5.600 6.100.900-4.400 4.300 1 6.100L12 17l-5.400 2.900 1-6.100L3.200 9.500l6.100-.900z',
  clock: 'M12 21a9 9 0 100-18 9 9 0 000 18zm0-14v5l3 2', pin: 'M12 21s7-6 7-12a7 7 0 10-14 0c0 6 7 12 7 12zm0-9a3 3 0 100-6 3 3 0 000 6z',
  out: 'M10 4H4v16h6M15 8l5 4-5 4M20 12H9', search: 'M11 18a7 7 0 100-14 7 7 0 000 14zm5-2l5 5',
}
export const Icon = ({ name, size = 18 }: { name: keyof typeof PATHS; size?: number }) =>
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={PATHS[name]} /></svg>

/** The mark: a brass lamp flame over a plate. */
export const Logo = () => <svg width="30" height="30" viewBox="0 0 32 32" fill="none" aria-hidden="true">
  <circle cx="16" cy="18" r="12.500" stroke="currentColor" strokeWidth="1.5" /><circle cx="16" cy="18" r="8" stroke="currentColor" strokeWidth="1" opacity=".5" />
  <path d="M16 2c4 4 5 7 3 9-1.500 1.800-4.500 1.800-6 0-2-2.500 1-5 3-9z" fill="#B58A55" /></svg>
