uniform vec2 u_in_sz;
int pmod(int a, int b) { return a - b * int(floor(float(a) / float(b))); }                                        // never negative (the % operator on a negative number differs between drivers)
float fmodp(float a, float b) { return a - b * floor(a / b); }                                                     // non-negative float modulo (like Python %)
int rfl(int i, int n) { int m = pmod(i, 2 * n); return m >= n ? 2 * n - 1 - m : m; }          // BORDER_REFLECT
int rfl101(int i, int n) { if (n < 2) return 0; int P = 2 * (n - 1); int m = pmod(i, P); return m >= n ? P - m : m; }   // BORDER_REFLECT_101
vec4 fetch(ivec2 i) { ivec2 n = ivec2(u_in_sz); return texelFetch(u_in, ivec2(rfl(i.x, n.x), rfl(i.y, n.y)), 0); }
vec4 fetch101(ivec2 i) { ivec2 n = ivec2(u_in_sz); return texelFetch(u_in, ivec2(rfl101(i.x, n.x), rfl101(i.y, n.y)), 0); }
vec4 fetch_clear(ivec2 i) { ivec2 n = ivec2(u_in_sz); return (i.x < 0 || i.x >= n.x || i.y < 0 || i.y >= n.y) ? vec4(0.0) : texelFetch(u_in, i, 0); }
vec4 fetch_rep(ivec2 i) { ivec2 n = ivec2(u_in_sz); return texelFetch(u_in, clamp(i, ivec2(0), n - 1), 0); }
vec4 bil(vec2 s) { vec2 f = floor(s); vec2 t = s - f; ivec2 i = ivec2(f);                                           // cv2.remap INTER_LINEAR, pixel index coordinates
  return mix(mix(fetch(i), fetch(i + ivec2(1, 0)), t.x), mix(fetch(i + ivec2(0, 1)), fetch(i + ivec2(1, 1)), t.x), t.y); }
vec4 bil_clear(vec2 s) { vec2 f = floor(s); vec2 t = s - f; ivec2 i = ivec2(f);                                     // BORDER_CONSTANT (0,0,0,0)
  return mix(mix(fetch_clear(i), fetch_clear(i + ivec2(1, 0)), t.x), mix(fetch_clear(i + ivec2(0, 1)), fetch_clear(i + ivec2(1, 1)), t.x), t.y); }
vec4 bil_rep(vec2 s) { vec2 f = floor(s); vec2 t = s - f; ivec2 i = ivec2(f);                                       // BORDER_REPLICATE
  return mix(mix(fetch_rep(i), fetch_rep(i + ivec2(1, 0)), t.x), mix(fetch_rep(i + ivec2(0, 1)), fetch_rep(i + ivec2(1, 1)), t.x), t.y); }
