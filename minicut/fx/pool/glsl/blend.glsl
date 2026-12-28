// Blend modes matching fxpack/kit.py:_blend (0=over, 1=behind, 2=replace, 3=add, 4=screen, 5=multiply, 6=overlay)
vec4 blend_fx(vec4 base, vec3 pat, float pa, int mode, float op) {
  float ia = base.a;
  vec3 rgb;
  float al;
  if (mode == 2) {
    float k = op * pa;
    rgb = mix(base.rgb, pat, k);
    al = max(ia, k);
  } else if (mode == 1) {
    float w_ = pa * (1.0 - ia) * op;
    rgb = (base.rgb * ia + pat * w_) / max(ia + w_, 1e-4);
    al = clamp(ia + w_, 0.0, 1.0);
  } else if (mode == 3 || mode == 4) {
    vec3 light = pat * (pa * op);
    float m = clamp(max(light.r, max(light.g, light.b)), 0.0, 1.0);
    al = ia + m - ia * m;
    vec3 bp = base.rgb * ia;
    vec3 pm = mode == 3 ? (bp + light) : (bp + light - bp * clamp(light, 0.0, 1.0));
    rgb = pm / max(al, 1e-4);
  } else if (mode == 5) {
    rgb = base.rgb * (1.0 - pa * op) + base.rgb * pat * (pa * op);
    al = ia;
  } else if (mode == 6) {
    vec3 ov = mix(1.0 - 2.0 * (1.0 - base.rgb) * (1.0 - pat), 2.0 * base.rgb * pat, step(base.rgb, vec3(0.5)));
    rgb = base.rgb + (ov - base.rgb) * (pa * op);
    al = ia;
  } else {
    rgb = mix(base.rgb, pat, pa * op);
    al = ia;
  }
  return vec4(clamp(rgb, 0.0, 1.0), al);
}
