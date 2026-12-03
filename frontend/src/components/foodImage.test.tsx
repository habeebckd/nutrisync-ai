import { fireEvent, screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { API, server } from '@/test/server';
import { renderRoute, signIn } from '@/test/utils';
import { defaultPicture, FoodImage } from './FoodImage';

const image = { url: 'https://api.openverse.org/v1/images/a/thumb/', source_url: 'https://www.flickr.com/photos/1', author: 'Asha', licence: 'CC BY 4.0' };

describe('FoodImage', () => {
  it('shows the photo with its credit, then the default picture if the photo breaks', async () => {
    signIn();
    server.use(http.get(`${API}/recipes/r1/image`, () => HttpResponse.json({ image, retry: false })));
    renderRoute(<FoodImage kind="recipes" id="r1" name="Aloo paratha" credit />);
    const img = await screen.findByRole('img', { name: 'Aloo paratha' });
    expect(screen.getByRole('link', { name: /Asha, CC BY 4.0/ })).toHaveAttribute('href', image.source_url);
    fireEvent.error(img);
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
    expect(screen.getByText('🫓')).toBeInTheDocument();
  });

  it('says when the photo shows a similar food', async () => {
    signIn();
    server.use(http.get(`${API}/foods/f1/image`, () => HttpResponse.json({ image, retry: false, similar: true })));
    renderRoute(<FoodImage kind="foods" id="f1" name="Poha" />);
    expect(await screen.findByRole('img', { name: 'Food similar to Poha' })).toBeInTheDocument();
    expect(screen.getByText('Similar')).toBeInTheDocument();
  });

  it('picks a default picture that matches the food', () => {
    expect(defaultPicture('Chicken curry')).toBe('🍗');
    expect(defaultPicture('Banana curd smoothie')).toBe('🥤');
    expect(defaultPicture('Bhindi', 'vegetable')).toBe('🥬');
    expect(defaultPicture('Mystery')).toBe('🍽️');
  });
});
