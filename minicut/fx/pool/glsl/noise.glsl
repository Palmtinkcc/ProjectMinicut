// Shared hash, value noise, and FBM library for GPU procedural/noise shaders
uint n_hash(uint x) {
  x ^= x >> 16u; x *= 0x7feb352du;
  x ^= x >> 15u; x *= 0x846ca68bu;
  x ^= x >> 16u;
  return x;
}

float n_rnd(ivec2 p, uint seed) {
  uint k = uint(p.x) * 1973u + uint(p.y) * 9277u + seed * 26699u + 911u;
  return float(n_hash(k)) * (1.0 / 4294967295.0);
}

float n_cubic_w(float x) {
  float a = abs(x);
  if (a <= 1.0) return 1.25 * a * a * a - 2.25 * a * a + 1.0;
  if (a < 2.0) return -0.75 * a * a * a + 3.75 * a * a - 6.0 * a + 3.0;
  return 0.0;
}

float n_value2(vec2 xy, float sx, float sy, uint seed, float t) {
  float ti = floor(t);
  float tf = t - ti;
  tf = tf * tf * (3.0 - 2.0 * tf);
  vec2 g = xy / vec2(max(2.0, sx), max(2.0, sy));
  ivec2 b = ivec2(floor(g));
  vec2 f = g - vec2(b);
  uint s0 = seed * 977u + uint(int(ti));
  uint s1 = s0 + 1u;
  float v = 0.0;
  for (int j = -1; j <= 2; j++) {
    float wy = n_cubic_w(f.y - float(j));
    for (int i = -1; i <= 2; i++) {
      float wx = n_cubic_w(f.x - float(i));
      ivec2 gp = b + ivec2(i, j);
      float c = n_rnd(gp, s0);
      if (tf > 1e-4) c = mix(c, n_rnd(gp, s1), tf);
      v += c * wx * wy;
    }
  }
  return clamp(v, 0.0, 1.0);
}

float n_fbm(vec2 xy, float scale, uint seed, float t, int octaves) {
  float tot = 0.0, amp = 1.0, norm = 0.0;
  float sc = scale;
  for (int o = 0; o < octaves; o++) {
    tot += amp * n_value2(xy, sc, sc, seed + uint(o) * 31u, t * (1.0 + float(o) * 0.5));
    norm += amp;
    amp *= 0.5;
    sc *= 0.5;
  }
  return tot / norm;
}
