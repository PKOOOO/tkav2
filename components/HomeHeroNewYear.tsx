import styles from './HomeHeroNewYear.module.css'

/** The "2027" numbers hanging from the top of the page, left of the home hero's heading. */
export default function HomeHeroNewYear() {
    return (
        <div className={styles.layer}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img className={styles.numbers} src='/decor/2027.webp' alt='2027' width={393} height={1200} loading='lazy' />
        </div>
    )
}
