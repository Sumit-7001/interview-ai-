import test from 'node:test';
import assert from 'node:assert/strict';
import { practiceScene } from '../src/lib/practiceScene.js';

for (const [width, hero, titleGap, gap, row] of [
  [746, 212, 70, 14, 164], [918, 212, 74, 14, 164],
  [581, 238, 65, 10, 172], [552.5, 245, 61, 10, 164],
  [351, 202, 55, 10, 164], [288, 270, 56, 10, 180],
]) {
  test('one continuous boat image at frame width ' + width, () => {
    const banner = { left: 35.5, top: -163.5, width, height: hero };
    const top = banner.top + hero + titleGap;
    const grid = { width, bottom: top + row * 2 + gap };
    const cards = Array.from({ length: 4 }, (_, i) => ({
      left: banner.left + (i % 2) * (width + gap) / 2,
      top: top + Math.floor(i / 2) * (row + gap),
      width: (width - gap) / 2, height: row,
    }));
    const scene = practiceScene(banner, grid, cards);
    const scale = scene.width / 1449;
    assert.ok(Math.abs(scene.height - scale * 1086) < 0.001);
    const boxes = [banner, ...cards];
    for (const [i, box] of boxes.entries()) {
      const { x, y } = scene.offsets[i];
      assert.ok(Math.abs(box.left + x - banner.left - scene.offsets[0].x) < 0.001);
      assert.ok(Math.abs(box.top + y - banner.top - scene.offsets[0].y) < 0.001);
      assert.ok(x <= 0.001 && y <= 0.001);
      assert.ok(x + scene.width >= box.width - 0.001 && y + scene.height >= box.height - 0.001);
    }
    const { x, y } = scene.offsets[2];
    assert.ok(x + 1105 * scale > 0 && x + 1204 * scale < cards[1].width);
    assert.ok(y + 506 * scale > 0 && y + 555 * scale < cards[1].height);
  });
}
