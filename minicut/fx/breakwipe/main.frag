//#use sampling
uniform vec3 u_l0, u_l1, u_r0, u_r1; uniform float u_hw;
vec4 _fetch_half(ivec2 i, bool left) {
  ivec2 n = ivec2(u_in_sz);
  if (i.x < 0 || i.x >= n.x || i.y < 0 || i.y >= n.y) return vec4(0.0);
  if (left ? (float(i.x) >= u_hw) : (float(i.x) < u_hw)) return vec4(0.0);
  return texelFetch(u_in, i, 0);
}
vec4 _bil_half(vec2 s, bool left) {
  vec2 f = floor(s); vec2 t = s - f; ivec2 i = ivec2(f);
  return mix(mix(_fetch_half(i, left), _fetch_half(i + ivec2(1, 0), left), t.x),
             mix(_fetch_half(i + ivec2(0, 1), left), _fetch_half(i + ivec2(1, 1), left), t.x), t.y);
}
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec4 L = _bil_half(vec2(dot(u_l0, vec3(xy, 1.0)), dot(u_l1, vec3(xy, 1.0))), true);
  vec4 R = _bil_half(vec2(dot(u_r0, vec3(xy, 1.0)), dot(u_r1, vec3(xy, 1.0))), false);
  float oa = R.a + L.a * (1.0 - R.a);
  vec3 rgb = (R.rgb * R.a + L.rgb * L.a * (1.0 - R.a)) / max(oa, 1e-4);
  o = vec4(clamp(rgb, 0.0, 1.0), oa);
}
