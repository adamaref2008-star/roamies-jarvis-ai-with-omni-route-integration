package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.VertexConsumer;

/** Light is drawn fainter by drawing it darker, which only works where it is added to the picture. With a shader pack it is laid over it, so there darker becomes clearer. */
public record Fade(VertexConsumer to) implements VertexConsumer {
   @Override public VertexConsumer addVertex(float x, float y, float z) { to.addVertex(x, y, z); return this; }
   @Override public VertexConsumer setUv(float u, float v) { to.setUv(u, v); return this; }
   @Override public VertexConsumer setUv1(int u, int v) { to.setUv1(u, v); return this; }
   @Override public VertexConsumer setUv2(int u, int v) { to.setUv2(u, v); return this; }
   @Override public VertexConsumer setNormal(float x, float y, float z) { to.setNormal(x, y, z); return this; }

   @Override public VertexConsumer setColor(int r, int g, int b, int a) {
      int top = Math.max(1, Math.max(r, Math.max(g, b)));
      to.setColor(r * 255 / top, g * 255 / top, b * 255 / top, a * top / 255);
      return this;
   }
}
