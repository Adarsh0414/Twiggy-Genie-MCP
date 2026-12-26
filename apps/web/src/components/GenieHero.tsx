import { Genie, Mood } from './Genie'

/** The large mascot with a soft halo and vapour under its tail. Decorative only; CSS sets the size. */
export function GenieHero({ mood = 'idle', small }: { mood?: Mood; small?: boolean }) {
  return <div className={`genie-stage ${small ? 'small' : ''}`} aria-hidden="true">
    <span className="smoke"><i /><i /><i /><i /><i /></span>
    <Genie mood={mood} size={190} />
  </div>
}
