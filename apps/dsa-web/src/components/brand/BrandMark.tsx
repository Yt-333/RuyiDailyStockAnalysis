import type React from 'react';
import { cn } from '../../utils/cn';

type BrandMarkSize = 'sm' | 'md' | 'lg' | 'hero';
type BrandMarkOrientation = 'horizontal' | 'stacked';

type BrandMarkProps = {
  className?: string;
  iconClassName?: string;
  textClassName?: string;
  size?: BrandMarkSize;
  orientation?: BrandMarkOrientation;
  showText?: boolean;
  showEnglish?: boolean;
  textTone?: 'light' | 'dark';
};

const iconSizeClass: Record<BrandMarkSize, string> = {
  sm: 'h-9 w-9',
  md: 'h-10 w-10',
  lg: 'h-16 w-16',
  hero: 'h-24 w-24',
};

const chineseTextClass: Record<BrandMarkSize, string> = {
  sm: 'text-sm',
  md: 'text-base',
  lg: 'text-3xl',
  hero: 'text-5xl sm:text-6xl',
};

const englishTextClass: Record<BrandMarkSize, string> = {
  sm: 'text-[10px]',
  md: 'text-[11px]',
  lg: 'text-sm',
  hero: 'text-sm sm:text-base',
};

export const BrandMark: React.FC<BrandMarkProps> = ({
  className,
  iconClassName,
  textClassName,
  size = 'md',
  orientation = 'horizontal',
  showText = true,
  showEnglish = false,
  textTone = 'light',
}) => {
  const stacked = orientation === 'stacked';

  return (
    <div
      role="img"
      aria-label="如意金股 RuyiDailyStockAnalysis"
      className={cn(
        'inline-flex min-w-0 items-center',
        stacked ? 'flex-col justify-center gap-3 text-center' : 'gap-2.5',
        className,
      )}
    >
      <img
        src="/brand/icon.svg"
        alt=""
        aria-hidden="true"
        className={cn('shrink-0 object-contain drop-shadow-[0_12px_28px_var(--nav-brand-shadow)]', iconSizeClass[size], iconClassName)}
      />
      {showText ? (
        <span className={cn('flex min-w-0 flex-col', stacked ? 'items-center' : 'items-start', textClassName)}>
          <span
            className={cn(
              'min-w-0 font-extrabold leading-none tracking-normal',
              textTone === 'dark'
                ? 'text-slate-950'
                : 'bg-gradient-to-r from-[var(--login-text-primary)] via-[var(--login-text-primary)] to-[var(--login-brand-end)] bg-clip-text text-transparent',
              chineseTextClass[size],
            )}
          >
            如意金股
          </span>
          {showEnglish ? (
            <span
              className={cn(
                'mt-1 min-w-0 font-bold tracking-[0.08em]',
                textTone === 'dark' ? 'text-slate-600' : 'text-[var(--login-text-muted)]',
                englishTextClass[size],
              )}
            >
              RuyiDailyStockAnalysis
            </span>
          ) : null}
        </span>
      ) : null}
    </div>
  );
};
