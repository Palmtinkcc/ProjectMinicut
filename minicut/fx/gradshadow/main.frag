//#use blend
uniform float u_ca, u_sa, u_e, u_sz, u_curve, u_op, u_mh; uniform vec3 u_col;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 n = (xy - u_size * 0.5) / u_mh;
  float d = n.x * u_ca + n.y * u_sa;
  float t = clamp((d / u_e + 1.0) * 0.5, 0.0, 1.0);
  float m = pow(smoothstep(1.0 - u_sz, 1.0, t), u_curve);
  o = blend_fx(c, u_col, m, 0, u_op);
}
