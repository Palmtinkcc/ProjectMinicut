uniform sampler2D u_sm, u_ln; uniform float u_lv, u_bst; uniform vec3 u_col;
void main() {
  vec4 orig = texture(u_in, v_uv);
  vec3 sm = texture(u_sm, v_uv).rgb;
  vec3 q = clamp((floor(sm * u_lv) + 0.5) / u_lv, 0.0, 1.0);
  vec3 hsv = bgr2hsv(q);
  hsv.y = clamp(hsv.y * u_bst, 0.0, 1.0);
  vec3 base = hsv2bgr(hsv);
  float ln = texture(u_ln, v_uv).r;
  o = vec4(clamp(mix(base, u_col, ln), 0.0, 1.0), orig.a);
}
