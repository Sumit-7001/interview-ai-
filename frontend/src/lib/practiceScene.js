// Pixel coordinates in practice-boat.webp. One crop spans the banner, gutters and cards.
const image = { width: 1449, height: 1086, boatX: 1155, boatY: 531 };

export function practiceScene(banner, grid, cards) {
  const height = grid.bottom - banner.top;
  const firstRow = cards[1];
  // Below 580px the arrow moves to the top of the card. Leave room for it.
  const boatTop = firstRow.top - banner.top + (grid.width <= 580 ? 60 : 38);
  const scale = Math.max(banner.width / image.width, height / image.height, boatTop / image.boatY);
  const width = image.width * scale;
  const renderedHeight = image.height * scale;
  const left = banner.left - (width - banner.width) * (image.boatX / image.width);
  const top = banner.top + Math.max(height - renderedHeight, boatTop - image.boatY * scale);
  return {
    width, height: renderedHeight,
    offsets: [banner, ...cards].map(box => ({ x: left - box.left, y: top - box.top })),
  };
}
