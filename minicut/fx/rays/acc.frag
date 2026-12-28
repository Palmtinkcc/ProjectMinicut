//#use blend
uniform sampler2D u_br; uniform vec2 u_br_sz, u_c; uniform int u_n; uniform float u_ln, u_gain; uniform vec3 u_col;
vec4 _fbr(ivec2 i) { ivec2 n = ivec2(u_br_sz); return (i.x < 0 || i.x >= n.x || i.y < 0 || i.y >= n.y) ? vec4(0.0) : texelFetch(u_br, i, 0); }
vec3 _bil_br(vec2 s) {
  vec2 f = floor(s); vec2 t = s - f; ivec2 i = ivec2(f);
  return mix(mix(_fbr(i).rgb, _fbr(i + ivec2(1, 0)).rgb, t.x),
             mix(_fbr(i + ivec2(0, 1)).rgb, _fbr(i + ivec2(1, 1)).rgb, t.x), t.y);
}
void main() {
  vec4 base = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  vec3 acc = vec3(0.0);
  float w_ = 1.0;
  for (int i = 0; i < u_n; i++) {
    float s = 1.0 + u_ln * float(i) / float(u_n);
    vec2 sp = u_c + (xy - u_c) / s;
    acc += _bil_br(sp) * w_;
    w_ *= 0.93;
  }
  vec3 rays = clamp(acc / float(u_n) * u_gain * u_col, 0.0, 1.0);
  o = blend_fx(base, rays, 1.0, 4, 1.0);
}
