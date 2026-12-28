//#use sampling
in vec3 v_inv0, v_inv1; in vec4 v_box; in float v_al;

void main() {
  vec2 dp = floor(gl_FragCoord.xy);
  vec2 sp = vec2(dot(v_inv0, vec3(dp, 1.0)), dot(v_inv1, vec3(dp, 1.0)));
  if (sp.x < v_box.x || sp.x >= v_box.z || sp.y < v_box.y || sp.y >= v_box.w) discard;
  vec4 c = bil_clear(sp);
  float a = c.a * v_al;
  o = vec4(c.rgb * a, a);
}
