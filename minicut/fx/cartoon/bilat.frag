//#use sampling
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  vec4 c0 = texelFetch(u_in, p, 0);
  vec3 acc = vec3(0.0);
  float ws = 0.0;
  float inv2s = -0.5 / (40.0 / 255.0 * (40.0 / 255.0));
  float inv2r = -0.5 / (7.0 * 7.0);
  for (int j = -3; j <= 3; j++) {
    for (int i = -3; i <= 3; i++) {
      vec3 c = fetch101(p + ivec2(i, j)).rgb;
      vec3 d = c - c0.rgb;
      float w = exp(float(i * i + j * j) * inv2r + dot(d, d) * inv2s);
      acc += c * w;
      ws += w;
    }
  }
  o = vec4(acc / ws, c0.a);
}
