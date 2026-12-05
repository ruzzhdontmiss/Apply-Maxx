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
      <rect
        x="3"
        y="4"
        width="22"
        height="20"
        rx="2"
        stroke="currentColor"
        strokeWidth="1.75"
      />
      <path
        d="M3.5 9.5L14 16.5L24.5 9.5"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinejoin="round"
      />
      <path
        d="M14 6.5L18 11.5H10L14 6.5Z"
        fill="#D96842"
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
