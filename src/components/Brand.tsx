export function BrandMark({ size = 22 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 28 28"
      fill="none"
      aria-hidden="true"
      className="brand-mark-svg"
    >
      <path
        d="M4 11.5L14 17.5L24 11.5V22.5C24 23.33 23.33 24 22.5 24H5.5C4.67 24 4 23.33 4 22.5V11.5Z"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinejoin="round"
      />
      <path
        d="M7.5 13.5V6.5C7.5 5.67 8.17 5 9 5H19C19.83 5 20.5 5.67 20.5 6.5V13.5"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinejoin="round"
      />
      <path
        d="M11.2 11.5L14 8.7L16.8 11.5M14 8.7V14.2"
        stroke="#D96842"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}

export function ArrowIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path
        d="M3 8H13M9 4L13 8L9 12"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}

export function OfferLetterHero() {
  return (
    <div className="offer-hero-stage" aria-label="Illustrative offer letter emerging from an envelope">
      <div className="offer-envelope">
        <div className="offer-envelope-back" />

        <article className="offer-sheet">
          <div className="offer-sheet-head">
            <span className="offer-sheet-brand">
              <BrandMark size={16} />
              <span>Apply-Maxx</span>
            </span>
            <span className="offer-seal">ILLUSTRATIVE OFFER</span>
          </div>

          <p className="offer-congrats">Congratulations</p>
          <h2 className="offer-title">Offer of Employment</h2>
          <p className="offer-intro">
            Following your application and interviews, we are pleased to extend an offer for the
            following role:
          </p>

          <dl className="offer-details">
            <div>
              <dt>Position</dt>
              <dd>Senior Product Engineer</dd>
            </div>
            <div>
              <dt>Company</dt>
              <dd>Northstar Systems</dd>
            </div>
            <div>
              <dt>Compensation</dt>
              <dd>$168,000 + Equity</dd>
            </div>
            <div>
              <dt>Start Date</dt>
              <dd>January 15</dd>
            </div>
          </dl>

          <div className="offer-sheet-foot">
            <span>Prepared with verified profile evidence</span>
            <span className="offer-signoff">Offer ready for review</span>
          </div>
        </article>

        <div className="offer-envelope-pocket" aria-hidden="true">
          <svg viewBox="0 0 640 210" preserveAspectRatio="none">
            <path d="M0 12L320 132L640 12V210H0V12Z" fill="#EFECE6" />
            <path d="M0 12L320 132L640 12" stroke="#DCD5CA" strokeWidth="1.5" fill="none" />
            <path d="M0 210L235 102" stroke="#E3DDD3" strokeWidth="1.2" fill="none" />
            <path d="M640 210L405 102" stroke="#E3DDD3" strokeWidth="1.2" fill="none" />
          </svg>
        </div>
      </div>
    </div>
  )
}
