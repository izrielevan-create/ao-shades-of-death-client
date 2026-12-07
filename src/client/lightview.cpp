/*
 * Copyright (c) 2010-2026 OTClient <https://github.com/edubart/otclient>
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in
 * all copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
 * THE SOFTWARE.
 */

#include "lightview.h"

#include "gameconfig.h"
#include "framework/core/eventdispatcher.h"
#include "framework/graphics/drawpoolmanager.h"
#include "framework/graphics/painter.h"
#include "framework/core/clock.h"
#include <cmath>

LightView::LightView(const Size& size) : m_pool(g_drawPool.get(DrawPoolType::LIGHT)) {
    m_mapSize = size;

    g_mainDispatcher.addEvent([this] {
        m_texture = std::make_shared<Texture>(m_mapSize);
        m_texture->setSmooth(true);
        if (m_texture->getSize() != m_mapSize)
            m_texture->setupSize(m_mapSize);
    });
}

bool LightView::isEnabled() const { return m_pool->isEnabled(); }
void LightView::setEnabled(const bool v) { m_pool->setEnable(v); }

void LightView::resize(const Size& size, const uint16_t tileSize) {
    if (m_mapSize == size && m_tileSize == tileSize)
        return;

    m_mapSize = size;
    m_tileSize = tileSize;
    m_pool->setScaleFactor(tileSize / g_gameConfig.getSpriteSize());

    m_lightData.tiles.resize(size.area());
    m_lightData.lights.clear();

    for (auto& pixels : m_pixels)
        pixels.resize(size.area() * 4);

    if (m_texture)
        m_texture->setupSize(m_mapSize);
}

void LightView::addLightSource(const Point& pos, const Light& light, const float brightness)
{
    if (!isDark() || light.intensity == 0) return;

    if (!m_lightData.lights.empty()) {
        auto& prevLight = m_lightData.lights.back();
        if (prevLight.pos == pos && prevLight.color == light.color) {
            prevLight.intensity = std::max<uint8_t>(prevLight.intensity, light.intensity);
            return;
        }
    }

    size_t hash = pos.hash();
    stdext::hash_combine(hash, light.intensity);
    stdext::hash_combine(hash, light.color);

    if (g_drawPool.getOpacity() < 1.f)
        stdext::hash_combine(hash, g_drawPool.getOpacity());

    if (m_pool->getHashController().put(hash)) {
        const float effectiveBrightness = std::min<float>(brightness, g_drawPool.getOpacity());
        m_lightData.lights.emplace_back(pos, light.intensity, light.color, effectiveBrightness);
    }
}

void LightView::resetShade(const Point& pos)
{
    const size_t index = (pos.y / m_tileSize) * m_mapSize.width() + (pos.x / m_tileSize);
    if (index >= m_lightData.tiles.size()) return;
    m_lightData.tiles[index] = m_lightData.lights.size();
}

void LightView::draw(const Rect& dest, const Rect& src)
{
    m_pool->getHashController().put(src.hash());
    m_pool->getHashController().put(m_globalLightColor.hash());
    if (s_aoSoft) {
        // lights breathe continuously: refresh the light map every frame (~60 Hz)
        m_pool->getHashController().put(static_cast<size_t>(g_clock.millis() / 16));
        m_pool->getHashController().put(s_aoAmbient.hash());
    }
    if (m_pool->getHashController().wasModified()) {
        if (s_aoSoft) aoUpdatePixels();
        else updatePixels();

        SpinLock::Guard guard(m_pool->getThreadLock());
        m_pixels[0].swap(m_pixels[1]);
        m_glowPixels[0].swap(m_glowPixels[1]);
        m_texSize[1] = m_texSize[0];
        m_updatePixel.store(true, std::memory_order_relaxed);
    }
    m_pool->getHashController().reset();

    const bool aoSoft = s_aoSoft;
    const float aoGlow = s_aoGlow;
    g_drawPool.addAction([=, this] {
        if (m_updatePixel.load(std::memory_order_relaxed)) {
            SpinLock::Guard guard(m_pool->getThreadLock());
            const Size texSize = aoSoft ? m_texSize[1] : m_mapSize;
            if (texSize.area() > 0 && m_pixels[1].size() >= static_cast<size_t>(texSize.area() * 4)) {
                if (m_texture->getSize() != texSize)
                    m_texture->setupSize(texSize);
                m_texture->updatePixels(m_pixels[1].data());
                if (aoSoft && m_glowPixels[1].size() >= static_cast<size_t>(texSize.area() * 4)) {
                    if (!m_glowTexture) {
                        m_glowTexture = std::make_shared<Texture>(texSize);
                        m_glowTexture->setSmooth(true);
                    }
                    if (m_glowTexture->getSize() != texSize)
                        m_glowTexture->setupSize(texSize);
                    m_glowTexture->updatePixels(m_glowPixels[1].data());
                }
            }
            m_updatePixel.store(false, std::memory_order_relaxed);
        }

        if (aoSoft != m_aoCoords) {
            m_aoCoords = aoSoft;
            m_dest = {};
            m_src = {};
        }
        updateCoords(dest, src);

        g_painter->setCompositionMode(CompositionMode::MULTIPLY);
        g_painter->resetTransformMatrix();
        g_painter->resetColor();
        g_painter->setTexture(m_texture);
        g_painter->drawCoords(m_coords);

        if (aoSoft && aoGlow > 0.f && m_glowTexture) {
            g_painter->setCompositionMode(CompositionMode::ADDITIVE);
            g_painter->setTexture(m_glowTexture);
            g_painter->drawCoords(m_coords);
        }
    });
}

void LightView::updateCoords(const Rect& dest, const Rect& src) {
    if (m_dest == dest && m_src == src)
        return;

    const auto& offset = src.topLeft();
    const auto& size = src.size();

    m_dest = dest;
    m_src = src;

    const float k = m_aoCoords ? static_cast<float>(s_aoRes) : 1.f; // texels per tile
    m_coords.clear();
    m_coords.addRect(RectF(m_dest.left(), m_dest.top(), m_dest.width(), m_dest.height()),
               RectF(k * offset.x / m_tileSize, k * offset.y / m_tileSize,
                     k * size.width() / m_tileSize, k * size.height() / m_tileSize));
}

// Ao soft light map. One pass per light over its bounding box into a float accumulator, then
// multiply-texel = ambient + sum(lights) and glow-texel = sum(lights) * s_aoGlow.
void LightView::aoUpdatePixels()
{
    const Size texSize = aoTexSize();
    const int W = texSize.width(), H = texSize.height();
    if (W <= 0 || H <= 0) return;
    m_texSize[0] = texSize;
    m_pixels[0].resize(static_cast<size_t>(W) * H * 4);
    m_glowPixels[0].resize(static_cast<size_t>(W) * H * 4);
    m_aoAcc.assign(static_cast<size_t>(W) * H * 3, 0.f);

    const float texel = static_cast<float>(m_tileSize) / s_aoRes;
    const float t = g_clock.millis() / 1000.f;
    const Color amb = s_aoAmbientOn ? s_aoAmbient : m_globalLightColor;

    for (const auto& light : m_lightData.lights) {
        // seed from the light's world position so the breathing does not change when the camera scrolls
        const int wx = (light.pos.x + m_aoOrigin.x) / 8, wy = (light.pos.y + m_aoOrigin.y) / 8;
        uint32_t seed = static_cast<uint32_t>(wx * 73856093) ^ static_cast<uint32_t>(wy * 19349663) ^ (light.color * 83492791u);
        seed ^= seed >> 13; seed *= 0x5bd1e995; seed ^= seed >> 15;
        const float p1 = (seed & 1023) / 1023.f * 6.2831f, p2 = ((seed >> 10) & 1023) / 1023.f * 6.2831f, p3 = ((seed >> 20) & 1023) / 1023.f * 6.2831f;
        const float flick = 1.f + 0.075f * std::sin(t * 1.9f + p1) + 0.045f * std::sin(t * 4.7f + p2) + 0.03f * std::sin(t * 11.3f + p3);
        // v5: tight pools - radius 0.7 tile per intensity step, a brighter core that falls off fast
        const float radius = light.intensity * m_tileSize * 0.7f * (1.f + 0.025f * std::sin(t * 1.3f + p3));
        const float peak = std::min<float>(1.f, 0.42f + light.intensity * 0.07f) * light.brightness * flick;
        const Color c = Color::from8bit(light.color);
        const float cr = c.rF() * peak, cg = c.gF() * peak, cb = c.bF() * peak;

        const float lx = light.pos.x / texel, ly = light.pos.y / texel, lr = radius / texel;
        const int x0 = std::max<int>(0, static_cast<int>(lx - lr)), x1 = std::min<int>(W - 1, static_cast<int>(lx + lr));
        const int y0 = std::max<int>(0, static_cast<int>(ly - lr)), y1 = std::min<int>(H - 1, static_cast<int>(ly + lr));
        const float inv = 1.f / lr;
        for (int y = y0; y <= y1; ++y) {
            const float dy = (y + .5f - ly);
            for (int x = x0; x <= x1; ++x) {
                const float dx = (x + .5f - lx);
                const float d = std::sqrt(dx * dx + dy * dy) * inv;
                if (d >= 1.f) continue;
                float f = 1.f - d;
                f = f * f * (3.f - 2.f * f); // smoothstep: soft edge, no ring
                f *= f * 0.7f + 0.3f;        // concentrated core: the pool stays under the lantern
                float* a = &m_aoAcc[(static_cast<size_t>(y) * W + x) * 3];
                a[0] += cr * f; a[1] += cg * f; a[2] += cb * f;
            }
        }
    }

    const float ar = amb.rF(), ag = amb.gF(), ab = amb.bF();
    auto* px = m_pixels[0].data();
    auto* gx = m_glowPixels[0].data();
    for (size_t i = 0, n = static_cast<size_t>(W) * H; i < n; ++i) {
        const float* a = &m_aoAcc[i * 3];
        // v5: soft shoulder instead of a hard clamp, so overlapping pools never form a flat plateau with a hard rim
        auto sh = [](float x) { return x < 0.62f ? x : 0.62f + 0.38f * (1.f - std::exp(-(x - 0.62f) / 0.38f)); };
        px[i * 4 + 0] = static_cast<uint8_t>(sh(ar + a[0]) * 255.f);
        px[i * 4 + 1] = static_cast<uint8_t>(sh(ag + a[1]) * 255.f);
        px[i * 4 + 2] = static_cast<uint8_t>(sh(ab + a[2]) * 255.f);
        px[i * 4 + 3] = 255;
        gx[i * 4 + 0] = static_cast<uint8_t>(std::min(1.f, a[0] * s_aoGlow) * 255.f);
        gx[i * 4 + 1] = static_cast<uint8_t>(std::min(1.f, a[1] * s_aoGlow) * 255.f);
        gx[i * 4 + 2] = static_cast<uint8_t>(std::min(1.f, a[2] * s_aoGlow) * 255.f);
        gx[i * 4 + 3] = 255;
    }
}

void LightView::updatePixels()
{
    m_texSize[0] = m_mapSize;
    const auto lightSize = m_lightData.lights.size();
    const auto mapWidth = m_mapSize.width();
    const auto mapHeight = m_mapSize.height();
    const auto tileCenterOffset = m_tileSize / 2;
    const auto invTileSize = 1.0f / m_tileSize;

    auto* pixelData = m_pixels[0].data();

    for (int y = 0; y < mapHeight; ++y) {
        for (int x = 0; x < mapWidth; ++x) {
            const auto centerX = x * m_tileSize + tileCenterOffset;
            const auto centerY = y * m_tileSize + tileCenterOffset;
            const auto index = y * mapWidth + x;

            auto r = m_globalLightColor.r();
            auto g = m_globalLightColor.g();
            auto b = m_globalLightColor.b();

            for (auto i = m_lightData.tiles[index]; i < lightSize; ++i) {
                const auto& light = m_lightData.lights[i];

                const auto dx = centerX - light.pos.x;
                const auto dy = centerY - light.pos.y;
                const auto distanceSq = dx * dx + dy * dy;

                const auto lightRadiusSq = (light.intensity * m_tileSize) * (light.intensity * m_tileSize);
                if (distanceSq > lightRadiusSq) continue;

                const auto distanceNorm = std::sqrt(distanceSq) * invTileSize;
                float intensity = (-distanceNorm + light.intensity) * 0.2f;
                if (intensity < 0.01f) continue;

                intensity = std::min<float>(intensity, 1.0f);

                const auto& lightColor = Color::from8bit(light.color) * intensity;

                r = std::max<int>(r, lightColor.r());
                g = std::max<int>(g, lightColor.g());
                b = std::max<int>(b, lightColor.b());
            }

            const auto colorIndex = index * 4;

            pixelData[colorIndex] = r;
            pixelData[colorIndex + 1] = g;
            pixelData[colorIndex + 2] = b;
            pixelData[colorIndex + 3] = 255;
        }
    }
}