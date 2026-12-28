in vec2 v_loc; in float v_rad; in vec3 v_col;
void main() {
  float aa = clamp(v_rad + 0.5 - length(v_loc), 0.0, 1.0);
  if (aa <= 0.0) discard;
  o = vec4(v_col * aa, aa);
}
