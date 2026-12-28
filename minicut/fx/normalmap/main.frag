//#use sampling
uniform sampler2D u_h; uniform vec2 u_h_sz; uniform float u_str, u_flip, u_a;
float _hv(ivec2 i) { ivec2 n = ivec2(u_h_sz); return texelFetch(u_h, ivec2(rfl101(i.x, n.x), rfl101(i.y, n.y)), 0).r; }
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  vec4 c = texelFetch(u_in, p, 0);
  float gx = ((_hv(p + ivec2(1, -1)) - _hv(p + ivec2(-1, -1)))
            + 2.0 * (_hv(p + ivec2(1, 0)) - _hv(p + ivec2(-1, 0)))
            + (_hv(p + ivec2(1, 1)) - _hv(p + ivec2(-1, 1)))) * u_str;
  float gy = ((_hv(p + ivec2(-1, 1)) - _hv(p + ivec2(-1, -1)))
            + 2.0 * (_hv(p + ivec2(0, 1)) - _hv(p + ivec2(0, -1)))
            + (_hv(p + ivec2(1, 1)) - _hv(p + ivec2(1, -1)))) * u_str * u_flip;
  vec3 n = normalize(vec3(-gx, -gy, 1.0)) * 0.5 + 0.5;
  vec3 bgr_n = vec3(n.z, n.y, n.x);
  o = vec4(clamp(mix(c.rgb, bgr_n, u_a), 0.0, 1.0), c.a);
}
