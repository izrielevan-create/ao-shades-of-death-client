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

#pragma once

#include "framework/graphics/coordsbuffer.h"
#include "framework/luaengine/luaobject.h"
#include "staticdata.h"
#include <atomic>
#include <framework/graphics/declarations.h>

class LightView final : public LuaObject
{
public:
    LightView(const Size& size);
    ~LightView() override { m_texture = nullptr; }

    void resize(const Size& size, uint16_t tileSize);
    void draw(const Rect& dest, const Rect& src);

    void addLightSource(const Point& pos, const Light& light, float brightness = 1.f);
    void resetShade(const Point& pos);

    void setGlobalLight(const Light& light)
    {
        m_isDark = light.intensity < 250;
        m_globalLightColor = Color::from8bit(light.color, light.intensity / static_cast<float>(UINT8_MAX));
    }

    bool isDark() const { return s_aoAmbientOn ? s_aoDark : m_isDark; }

    // ---- Ao soft lighting (Ao: Shades of Death) --------------------------------------------------------------
    // Off by default (stock OTClient behaviour). When on: the light map is computed at s_aoRes texels per tile with a
    // smooth radial falloff, lights ADD instead of max(), every light breathes on its own seeded sine mix (stable in
    // world space), and an extra glow pass is drawn with true additive blending on top of the multiply pass.
    inline static bool s_aoSoft = false;
    inline static float s_aoGlow = 0.f;
    inline static int s_aoRes = 8;
    inline static bool s_aoAmbientOn = false;
    inline static bool s_aoDark = false;
    inline static Color s_aoAmbient = Color::white;
    void setAoOrigin(const Point& p) { m_aoOrigin = p; }
    bool isEnabled() const;
    void setEnabled(const bool v);
    void clear() {
        m_lightData.lights.clear();
        m_lightData.tiles.assign(m_mapSize.area(), {});
    }

private:
    struct TileLight : Light
    {
        Point pos;
        float brightness{ 1.f };

        TileLight(const Point& pos, const uint8_t intensity, const uint8_t color, const float brightness) : Light(intensity, color), pos(pos), brightness(brightness) {}
    };

    struct LightData
    {
        std::vector<size_t> tiles;
        std::vector<TileLight> lights;
    };

    void updateCoords(const Rect& dest, const Rect& src);
    void updatePixels();
    void aoUpdatePixels();
    Size aoTexSize() const { return s_aoSoft ? Size(m_mapSize.width() * s_aoRes, m_mapSize.height() * s_aoRes) : m_mapSize; }

    bool m_isDark{ false };

    Size m_mapSize;
    uint16_t m_tileSize{ 32 };
    Color m_globalLightColor{ Color::white };

    DrawPool* m_pool{ nullptr };

    Rect m_dest, m_src;
    CoordsBuffer m_coords;
    TexturePtr m_texture;
    LightData m_lightData;
    std::array<std::vector<uint8_t>, 2> m_pixels;
    std::array<std::vector<uint8_t>, 2> m_glowPixels;
    std::vector<float> m_aoAcc;
    TexturePtr m_glowTexture;
    Size m_texSize[2];
    bool m_aoCoords{ false };
    Point m_aoOrigin;
    std::atomic_bool m_updatePixel{ false };
};
