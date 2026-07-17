import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { BrandMark } from '../BrandMark';

describe('BrandMark', () => {
  it('renders the bilingual brand lockup', () => {
    render(<BrandMark showEnglish />);

    expect(screen.getByRole('img', { name: '如意金股 RuyiDailyStockAnalysis' })).toBeInTheDocument();
    expect(screen.getByText('如意金股')).toBeInTheDocument();
    expect(screen.getByText('RuyiDailyStockAnalysis')).toBeInTheDocument();
  });

  it('supports icon-only rendering for collapsed navigation', () => {
    render(<BrandMark showText={false} />);

    expect(screen.getByRole('img', { name: '如意金股 RuyiDailyStockAnalysis' })).toBeInTheDocument();
    expect(screen.queryByText('如意金股')).not.toBeInTheDocument();
  });
});
