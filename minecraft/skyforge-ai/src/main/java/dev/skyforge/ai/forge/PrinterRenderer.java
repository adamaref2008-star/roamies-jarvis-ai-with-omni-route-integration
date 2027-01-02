package dev.skyforge.ai.forge;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.ai.motion.Plates;
import dev.skyforge.ai.rig.Arm;
import dev.skyforge.ai.motion.SuitUp;
import dev.skyforge.client.Draw;
import dev.skyforge.client.SuitModel;
import dev.skyforge.client.SuitRender;
import dev.skyforge.client.SuitTypes;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitArmorItem;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.blockentity.BlockEntityRenderer;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import org.joml.Matrix4f;
import org.joml.Vector3f;

/**
 * An upright gate: two rail towers, a back wall and a heavy header. A print bridge rides the rails round the suit, two arms work from the floor and two
 * hang from the header. The suit is first scanned out in light, then bare plates are set and welded from the boots up, then the bridge paints it on its way down.
 */
public class PrinterRenderer implements BlockEntityRenderer<PrinterBlock.Machine> {
   private static final float FLOOR = 0.19F, SUIT = 2.1F, SCAN = 0.13F, BUILT = 0.8F, TOP = 2.55F, TOWER = 0.94F, BACK = -0.5F;
   private final ModelPart tower = Arm.part(c().texOffs(96, 32).addBox(-2, 0, -2.5F, 4, 10, 5).texOffs(0, 32).addBox(-2.5F, 0.5F, -1.6F, 5, 4, 3.2F).texOffs(0, 32).addBox(-2.5F, 5.3F, -1.6F, 5, 4.2F, 3.2F)
      .texOffs(64, 32).addBox(-1.2F, 1, 2.3F, 0.6F, 8, 0.7F).texOffs(64, 32).addBox(0.6F, 1, 2.3F, 0.6F, 8, 0.7F));
   private final ModelPart foot = Arm.part(c().texOffs(0, 32).addBox(-3.2F, 0, -3.6F, 6.4F, 2.2F, 8).texOffs(64, 32).addBox(-2.7F, 2.2F, -3, 5.4F, 0.8F, 6.4F).texOffs(96, 32).addBox(-2, 0, 4.2F, 4, 1.4F, 2.4F));
   private final ModelPart panel = Arm.part(c().texOffs(96, 32).addBox(-6.3F, 0, -0.5F, 12.6F, 9.6F, 0.8F).texOffs(32, 32).addBox(-5.6F, 0.8F, 0.1F, 4.8F, 8, 0.6F).texOffs(32, 32).addBox(0.8F, 0.8F, 0.1F, 4.8F, 8, 0.6F));
   private final ModelPart beam = Arm.part(c().texOffs(0, 32).addBox(-5.6F, 0, -3, 11.2F, 3.6F, 4).texOffs(96, 32).addBox(-5.2F, 0.6F, 0.8F, 10.4F, 2.4F, 1.6F).texOffs(64, 32).addBox(-5.6F, 3.4F, -2.4F, 11.2F, 0.7F, 2.8F));
   private final ModelPart housing = Arm.part(c().texOffs(0, 32).addBox(-3.6F, -1.2F, -2, 7.2F, 6, 6).texOffs(64, 32).addBox(-2.9F, -0.6F, 3.8F, 5.8F, 4.8F, 0.7F).texOffs(96, 32).addBox(-4.4F, 0.4F, -1, 0.9F, 2.8F, 4).texOffs(96, 32).addBox(3.5F, 0.4F, -1, 0.9F, 2.8F, 4));
   private final ModelPart slider = Arm.part(c().texOffs(0, 32).addBox(-2.9F, -1.6F, -3.1F, 5.8F, 3.2F, 6.4F).texOffs(64, 32).addBox(-3.2F, -0.5F, -2, 6.4F, 1, 4));
   private final ModelPart rail = Arm.part(c().texOffs(96, 32).addBox(-0.9F, -0.8F, 0, 1.8F, 1.6F, 7.4F).texOffs(0, 32).addBox(-1.2F, -0.5F, 0.6F, 2.4F, 1, 5.8F));
   private final ModelPart nozzle = Arm.part(c().texOffs(0, 32).addBox(-1.1F, -1.3F, -1.1F, 2.2F, 2.6F, 2).texOffs(64, 32).addBox(-0.7F, -0.7F, 0.8F, 1.4F, 1.4F, 1.1F).texOffs(96, 32).addBox(-0.35F, -0.35F, 1.8F, 0.7F, 0.7F, 0.8F));
   private final ModelPart screen = Arm.part(c().texOffs(96, 32).addBox(-4.6F, -3.2F, -0.5F, 9.2F, 6.4F, 0.6F).texOffs(0, 32).addBox(-5, -3.6F, -0.7F, 10, 0.6F, 1).texOffs(0, 32).addBox(-5, 3, -0.7F, 10, 0.6F, 1).texOffs(64, 32).addBox(-0.6F, -13, -1, 1.2F, 10, 0.8F).texOffs(0, 32).addBox(-2, -14, -2, 4, 1.2F, 4));

   private static CubeListBuilder c() {
      return CubeListBuilder.create();
   }

   @Override
   public AABB getRenderBoundingBox(PrinterBlock.Machine m) {
      return new AABB(m.getBlockPos()).inflate(1.9, 3, 1.9);
   }

   private static void put(ModelPart p, PoseStack pose, MultiBufferSource buffers, RenderType metal, int light, double x, double y, double z, float yaw) {
      pose.pushPose();
      pose.translate(x, y, z);
      pose.mulPose(Axis.YP.rotationDegrees(yaw));
      p.render(pose, buffers.getBuffer(metal), light, OverlayTexture.NO_OVERLAY);
      pose.popPose();
   }

   @Override
   public void render(PrinterBlock.Machine m, float partial, PoseStack pose, MultiBufferSource buffers, int light, int overlay) {
      Suit suit = m.suit();
      Blueprint b = suit == null ? null : Forge.of(suit);
      int colour = b == null ? 0x4FE8FF : b.glow;
      boolean busy = suit != null && m.age < PrinterBlock.TIME;
      float time = m.getLevel().getGameTime() % 100000 + partial;
      float done = suit == null ? 0 : Math.min(1, (m.age + (busy ? partial : 0)) / PrinterBlock.TIME);
      Player inside = suit != null ? null : SuitUp.inside(m.getBlockPos(), m.getLevel());
      boolean weld = inside != null || busy && done >= SCAN && done < BUILT, sheet = busy && !weld;
      RenderType metal = Arm.metal();
      pose.pushPose();
      pose.translate(0.5, 0, 0.5);
      pose.mulPose(Axis.YP.rotationDegrees(-m.yaw));
      for (int s = -1; s <= 1; s += 2) {
         put(foot, pose, buffers, metal, light, s * TOWER, 0, BACK, 0);
         for (int k = 0; k < 4; k++) {
            put(tower, pose, buffers, metal, light, s * TOWER, 0.12 + k * 0.625, BACK, 0);
            put(panel, pose, buffers, metal, light, s * 0.4, 0.14 + k * 0.61, BACK - 0.1, 0);
         }
         put(beam, pose, buffers, metal, light, s * 0.7, TOP, BACK + 0.06, 0);
         put(beam, pose, buffers, metal, light, s * 0.35, TOP + 0.02, BACK + 0.07, 0);
      }
      put(housing, pose, buffers, metal, light, 0, TOP, 0.02, 0);
      // how high the bridge is: up with the scan, up with the work, down with the paint
      float at = suit == null ? inside != null ? 1.2F + 0.9F * Mth.sin(time * 0.06F) : 2.28F : !busy ? 2.28F
         : done < SCAN ? FLOOR + SUIT * done / SCAN : done < BUILT ? 0.3F + 1.9F * (done - SCAN) / (BUILT - SCAN) + 0.03F * Mth.sin(time * 0.13F) : FLOOR + SUIT * (1 - (done - BUILT) / (1 - BUILT));
      bridge(pose, buffers, metal, light, at, time, weld);
      arms(m, pose, buffers, light, at, time, busy || inside != null, weld, colour);
      if (suit != null) {
         suit(m, suit, done, colour, pose, buffers, light);
      }
      lights(pose, buffers, colour, time, busy || inside != null, suit == null ? 0 : done, at);
      VertexConsumer vc = Gfx.energy(buffers);
      if (weld) {
         sparks(m, pose, vc, at, time);
      }
      if (sheet) {                                                      // a sheet of light stretched across the bridge
         for (int i = 0; i < 9; i++) {
            float z = -0.4F + 0.8F * Mth.frac(i / 9F + time * 0.02F), k = 1 - Math.abs(z) * 2.2F;
            Draw.beam(vc, pose, new Vec3(-0.6, at, z), new Vec3(0.6, at, z), 0.007F, colour, 0.75F * Math.max(0, k));
         }
         float z = 0.4F * Mth.sin(time * 0.5F);
         Draw.beam(vc, pose, new Vec3(-0.62, at, z), new Vec3(0.62, at, z), 0.018F, 0xFFFFFF, 0.95F);
         for (int s = -1; s <= 1; s += 2) {
            Draw.beam(vc, pose, new Vec3(s * 0.62, at, -0.42), new Vec3(s * 0.62, at, 0.42), 0.02F, colour, 0.9F);
         }
      }
      if (suit == null && inside == null) {                             // nobody in it yet: a figure of light waits on the pad
         for (int i = 0; i < 16; i++) {
            float y = FLOOR + 0.1F + i * 0.125F, k = Math.max(0, Mth.sin(time * 0.07F - i * 0.45F));
            float wide = i < 7 ? 0.17F : i < 12 ? 0.2F + 0.02F * (i - 7) : i == 12 ? 0.09F : 0.13F;
            Arm.ring(pose, vc, y, wide - 0.01F, wide, 4, Mth.PI / 4, 1, colour, 0.14F + 0.45F * k);
         }
      }
      if (suit != null && !busy) {
         core(pose, buffers, m, b, time, partial);
      }
      board(m, suit, pose, buffers, metal, light, colour, done, time, busy);
      pose.popPose();
   }

   /** The bridge: two heavy sliders on the towers, a rail forward along each side of the suit, and five print heads looking in. */
   private void bridge(PoseStack pose, MultiBufferSource buffers, RenderType metal, int light, float at, float time, boolean weld) {
      for (int s = -1; s <= 1; s += 2) {
         put(slider, pose, buffers, metal, light, s * TOWER, at, BACK, 0);
         put(rail, pose, buffers, metal, light, s * 0.72, at, BACK + 0.08, 0);
         put(rail, pose, buffers, metal, light, s * 0.72, at, BACK + 0.52, 0);
         put(rail, pose, buffers, metal, light, s * 0.3 - 0.23, at, BACK + 0.1, 90);
         for (int k = 0; k < 2; k++) {
            put(nozzle, pose, buffers, metal, light, s * 0.66, at, head(s, k, time, weld), -s * 90);
         }
      }
      put(nozzle, pose, buffers, metal, light, weld ? 0.3 * Mth.sin(time * 0.11F) : 0, at, BACK + 0.2, 0);
   }

   /** Where along its rail a print head is. */
   private static float head(int side, int k, float time, boolean weld) {
      return k * 0.42F - 0.16F + (weld ? 0.1F * Mth.sin(time * (0.14F + k * 0.05F) + side * 1.3F) : 0);
   }

   /** Two arms on the floor in front and two hanging from the header: hands bring plates, torches close them. */
   private static void arms(PrinterBlock.Machine m, PoseStack pose, MultiBufferSource buffers, int light, float at, float time, boolean live, boolean weld, int colour) {
      for (int i = 0; i < 4; i++) {
         boolean high = i > 1, torch = i == 1 || i == 2;
         int side = i % 2 == 0 ? 1 : -1;
         float s = high ? 0.5F : 0.56F, beat = Mth.sin(time * 0.1F + i * 1.9F), jab = weld ? Math.max(0, beat) : 0;
         float reach = weld ? Mth.lerp(jab, 0.72F, 0.34F) : live ? 0.86F : 0.8F;
         float up = weld ? Mth.clamp(at + 0.12F * Mth.sin(time * 0.07F + i), 0.35F, 2.1F) : high ? 2.0F : 0.75F + 0.04F * Mth.sin(time * 0.05F + i);
         if (weld && !high) {
            up = Math.min(up, 1.5F);
         } else if (weld) {
            up = Math.max(up, 1.0F);
         }
         pose.pushPose();
         pose.mulPose(Axis.YP.rotationDegrees(high ? side > 0 ? 8 : 172 : side > 0 ? -38 : 218));
         if (high) {                                                    // hung upside down, so heights count from the header
            pose.translate(0, TOP, 0);
            pose.mulPose(Axis.XP.rotationDegrees(180));
            up = TOP - up;
         }
         pose.scale(s, s, s);
         Arm.draw(pose, buffers, light, (high ? 0.84F : 0.98F) / s, reach / s, up / s, (weld ? 0.28F : 0.1F) * Mth.sin(time * 0.06F + i * 2), torch ? -1 : weld ? jab > 0.5F ? 0.2F : 1 : 0.4F + 0.3F * Mth.sin(time * 0.04F + i),
            weld ? 0.5F * Mth.sin(time * 0.09F + i) : 0, weld && !torch && jab < 0.6F, colour, torch ? weld && jab > 0.6F ? 1 : 0 : weld ? 0.8F : 0.3F);
         pose.popPose();
      }
   }

   private static void sparks(PrinterBlock.Machine m, PoseStack pose, VertexConsumer vc, float at, float time) {
      for (int i = 0; i < 4; i++) {
         int s = i < 2 ? -1 : 1;
         float z = head(s, i % 2, time, true), on = Mth.sin(time * 0.33F + i * 1.7F);
         if (on < -0.2F) {
            continue;
         }
         Vec3 from = new Vec3(s * 0.5, at, z), to = new Vec3(s * (0.2 + 0.04 * Mth.sin(time * 0.3F + i)), at + 0.07 * Mth.sin(time * 0.41F + i), z * 0.5);
         Draw.beam(vc, pose, from, to, 0.014F, 0xFFF2DC, 1);
         Draw.beam(vc, pose, from, to, 0.045F, 0xFF8A3A, 0.3F);
         pose.pushPose();
         pose.translate(to.x, to.y, to.z);
         Draw.orb(vc, pose, 0.06F + 0.03F * Mth.sin(time * 2.3F + i), 0xFFB066, 0.9F);
         pose.popPose();
         if (!Gfx.mirroring && Gfx.inLevel() && m.getLevel().random.nextInt(10) == 0 && !Minecraft.getInstance().isPaused()) {
            Vector3f w = pose.last().pose().transformPosition(new Vector3f((float)to.x, (float)to.y, (float)to.z));
            Vec3 cam = Minecraft.getInstance().gameRenderer.getMainCamera().getPosition();
            m.getLevel().addParticle(ParticleTypes.ELECTRIC_SPARK, w.x + cam.x, w.y + cam.y, w.z + cam.z, s * 0.5, 0.25, 0.2);
         }
      }
   }

   private static void lights(PoseStack pose, MultiBufferSource buffers, int colour, float time, boolean live, float done, float at) {
      VertexConsumer vc = Gfx.energy(buffers);
      for (int s = -1; s <= 1; s += 2) {
         for (int k = 0; k < 20; k++) {                                 // the towers fill up with the work, and a pulse climbs them
            float y = 0.22F + k * 0.118F, pulse = (float)Math.pow(Math.max(0, Mth.sin(time * (live ? 0.3F : 0.07F) - k * 0.42F)), 3);
            boolean full = done > 0 && k < done * 20;
            Draw.beam(vc, pose, new Vec3(s * TOWER, y, BACK + 0.17), new Vec3(s * TOWER, y + 0.075, BACK + 0.17), 0.024F, full ? 0xFFFFFF : colour, full ? 0.9F : 0.25F + 0.75F * pulse);
         }
         for (int k = 0; k < 7; k++) {                                  // the wall thinks: bars that rise and fall
            float h = 0.1F + 0.26F * (0.5F + 0.5F * Mth.sin(time * (live ? 0.17F : 0.04F) + k * 1.3F + s)), x = s * (0.3F + k * 0.07F);
            Draw.beam(vc, pose, new Vec3(x, 1.95, BACK - 0.03), new Vec3(x, 1.95 + h, BACK - 0.03), 0.014F, colour, 0.55F);
         }
         Draw.beam(vc, pose, new Vec3(s * 0.79, at, BACK + 0.14), new Vec3(s * 0.79, at, 0.44), 0.014F, colour, 0.9F);
         Draw.beam(vc, pose, new Vec3(s * 0.28, TOP + 0.12, BACK + 0.22), new Vec3(s * 0.98, TOP + 0.12, BACK + 0.22), 0.016F, colour, live ? 0.95F : 0.55F);
      }
      // the forge core in the header
      pose.pushPose();
      pose.translate(0, TOP + 0.11, 0.315);
      Draw.ring(vc, pose, 0.105F, 0.13F, 32, 0, 1, colour, 0.9F);
      Draw.ring(vc, pose, 0.07F, 0.09F, 24, time * (live ? 0.16F : 0.03F), 0.7F, 0xFFFFFF, 0.8F);
      Draw.orb(vc, pose, 0.06F + 0.01F * Mth.sin(time * 0.15F), colour, 1);
      pose.popPose();
      // the pad: a square track, corner brackets and a dial that counts the work
      Arm.ring(pose, vc, FLOOR + 0.012F, 0.60F, 0.625F, 4, Mth.PI / 4, 1, colour, live ? 0.9F : 0.5F);
      Arm.ring(pose, vc, FLOOR + 0.014F, 0.34F, 0.36F, 40, time * (live ? 0.05F : 0.01F), 0.7F, colour, 0.7F);
      for (int i = 0; i < 40; i++) {
         float a = i * Mth.TWO_PI / 40;
         boolean lit = i < done * 40;
         Draw.beam(vc, pose, new Vec3(Mth.sin(a) * 0.375, FLOOR + 0.015, Mth.cos(a) * 0.375), new Vec3(Mth.sin(a) * 0.41, FLOOR + 0.015, Mth.cos(a) * 0.41), 0.012F, lit ? 0xFFFFFF : colour, lit ? 1 : 0.3F);
      }
   }

   /** The control board at the front corner: what it is making, how far it is, and a figure that fills in. */
   private void board(PrinterBlock.Machine m, Suit suit, PoseStack pose, MultiBufferSource buffers, RenderType metal, int light, int colour, float done, float time, boolean busy) {
      pose.pushPose();
      pose.translate(-1.12, 0.88, 0.62);
      pose.mulPose(Axis.YP.rotationDegrees(24));
      screen.render(pose, buffers.getBuffer(metal), light, OverlayTexture.NO_OVERLAY);
      VertexConsumer vc = Gfx.energy(buffers);
      float z = 0.02F;
      Draw.beam(vc, pose, new Vec3(-0.25, -0.13, z), new Vec3(0.25, -0.13, z), 0.014F, colour, 0.25F);
      if (suit != null) {
         Draw.beam(vc, pose, new Vec3(-0.25, -0.13, z + 0.003), new Vec3(-0.25 + 0.5 * Math.max(0.01, done), -0.13, z + 0.003), 0.014F, 0xFFFFFF, 0.95F);
      }
      for (int i = 0; i < 12; i++) {
         float h = 0.02F + 0.035F * (0.5F + 0.5F * Mth.sin(time * (busy ? 0.3F : 0.06F) + i * 0.9F));
         Draw.beam(vc, pose, new Vec3(-0.24 + i * 0.0436, -0.095, z), new Vec3(-0.24 + i * 0.0436, -0.095 + h, z), 0.009F, colour, 0.7F);
      }
      Minecraft mc = Minecraft.getInstance();
      if (mc.player != null && mc.player.distanceToSqr(Vec3.atCenterOf(m.getBlockPos())) < 144) {
         String name = suit == null ? "SUIT PRINTER" : suit.displayName;
         String say = suit == null ? "Ready" : busy ? (done < SCAN ? "Scanning " : done < BUILT ? "Building " : "Painting ") + (int)(done * 100) + "%" : m.cored ? "Step in" : "Pick a core";
         line(pose, buffers, mc, name, 0.15F, colour, z);
         line(pose, buffers, mc, say, 0.05F, 0xFFFFFF, z);
      }
      pose.popPose();
   }

   private static void line(PoseStack pose, MultiBufferSource buffers, Minecraft mc, String say, float y, int rgb, float z) {
      float size = Math.min(0.0075F, 0.5F / Math.max(1, mc.font.width(say)));
      pose.pushPose();
      pose.translate(0, y, z);
      pose.scale(size, -size, size);
      mc.font.drawInBatch(say, -mc.font.width(say) / 2F, 0, 0xFF000000 | rgb, false, pose.last().pose(), buffers, net.minecraft.client.gui.Font.DisplayMode.NORMAL, 0, 15728880);
      pose.popPose();
   }

   /** Before one is picked: an empty socket blinking in the chest. Then the core comes down from the crown, turns to face the chest and goes in. */
   private static void core(PoseStack pose, MultiBufferSource buffers, PrinterBlock.Machine m, Blueprint b, float time, float partial) {
      VertexConsumer vc = Gfx.energy(buffers);
      Vec3 chest = new Vec3(0, FLOOR + 1.27, 0.2);
      if (!m.cored) {
         pose.pushPose();
         pose.translate(chest.x, chest.y, chest.z + 0.02);
         float k = (time % 30) / 30;
         Draw.ring(vc, pose, 0.07F, 0.085F, 24, 0, 1, b.glow, 0.5F + 0.5F * Mth.sin(time * 0.25F));
         Draw.ring(vc, pose, 0.09F + k * 0.25F, 0.095F + k * 0.25F, 32, 0, 1, b.glow, 1 - k);
         pose.popPose();
         pose.pushPose();
         pose.translate(0, FLOOR + SUIT + 0.3, 0.3);
         pose.mulPose(Axis.YP.rotation(time * 0.05F));
         Draw.ring(vc, pose, 0.1F, 0.12F, 24, time * 0.1F, 0.7F, b.glow, 0.9F);
         pose.popPose();
         return;
      }
      if (m.seat >= PrinterBlock.SEATED) {
         return;
      }
      float t = Mth.clamp((m.seat + partial) / 26F, 0, 1), k = t * t * (3 - 2 * t);
      CoreSpec c = m.core.isEmpty() ? null : Forge.cores().get(m.core);
      c = c == null ? CoreScreen.plain(b.glow) : c;
      pose.pushPose();
      if (t < 1) {
         Vec3 from = new Vec3(0, FLOOR + SUIT + 0.35, 0.3), at = from.lerp(chest, k).add(0, 0, Math.sin(k * Math.PI) * 0.55);
         pose.translate(at.x, at.y, at.z);
         pose.mulPose(Axis.YP.rotation((1 - k) * 9));
         pose.scale(1, -1, 0.3F);
         Heart.show(pose, buffers.getBuffer(SuitTypes.ENERGY), c, Mth.lerp(k, 0.2F, 0.1F), time);
      } else {
         float out = (m.seat + partial - 26) / 8F;
         pose.translate(chest.x, chest.y, chest.z + 0.03);
         Draw.ring(Gfx.energy(buffers), pose, out * 0.9F, out * 0.9F + 0.05F, 40, 0, 1, c.colour, 1 - out);
         Draw.orb(Gfx.energy(buffers), pose, 0.3F * (1 - out), c.colour, 1 - out);
      }
      pose.popPose();
   }

   private static void suit(PrinterBlock.Machine m, Suit suit, float done, int colour, PoseStack pose, MultiBufferSource buffers, int light) {
      var player = Minecraft.getInstance().player;
      if (player == null) {
         return;
      }
      float time = m.getLevel().getGameTime() % 100000;
      pose.pushPose();
      pose.translate(0, FLOOR, 0);
      Matrix4f at = pose.last().pose();
      Vector3f floor = at.transformPosition(new Vector3f()), up = at.transformPosition(new Vector3f(0, 1, 0)).sub(floor);
      boolean scan = done < SCAN;
      float spin = scan ? 1 - done / SCAN : 0;
      pose.mulPose(Axis.YP.rotationDegrees(180 + 360 * spin * spin));
      pose.scale(-1, -1, 1);
      pose.translate(0, -1.58, 0);
      float paintLine = done >= 1 ? -1 : done < BUILT ? 100 : SUIT * (1 - (done - BUILT) / (1 - BUILT));
      int n = 0;
      for (EquipmentSlot slot : new EquipmentSlot[]{EquipmentSlot.FEET, EquipmentSlot.LEGS, EquipmentSlot.CHEST, EquipmentSlot.HEAD}) {
         SuitModel body = SuitRender.model(suit, slot, player);
         Dress.stand(body, slot);
         ResourceLocation paint = SuitArmorItem.texture(suit, 0, false);
         RenderType solid = Gfx.clearCoat() ? SuitTypes.coat(paint) : RenderType.armorCutoutNoCull(paint), glow = SuitTypes.glow(SuitArmorItem.texture(suit, 0, true));
         float part = ((done - SCAN) / (BUILT - SCAN)) * 4 - n++;     // this piece's share of the building
         if (part < 1) {
            float k = scan ? 0.3F + 0.06F * Mth.sin(time * 0.9F) : 0.13F;
            float edge = scan ? SUIT * done / SCAN : 100;
            body.renderToBuffer(pose, new Cut(buffers.getBuffer(SuitTypes.glow(paint)), floor, up, edge, true), 15728640, OverlayTexture.NO_OVERLAY, 0xFF000000 | Skins.mix(0, colour, k));
         }
         if (part <= 0) {
            continue;
         }
         if (done < BUILT) {
            RenderType steel = Gfx.clearCoat() ? SuitTypes.coat(Dress.bare()) : RenderType.armorCutoutNoCull(Dress.bare());
            Plates.draw(body, pose, buffers.getBuffer(steel), light, -1, 1.1F, order -> (part * 1.7F - order * 0.7F) / 0.98F, null);
            continue;
         }
         if (done < 1) {
            RenderType steel = Gfx.clearCoat() ? SuitTypes.coat(Dress.bare()) : RenderType.armorCutoutNoCull(Dress.bare());
            body.renderToBuffer(pose, new Cut(buffers.getBuffer(steel), floor, up, paintLine, true), light, OverlayTexture.NO_OVERLAY);
         }
         body.renderToBuffer(pose, new Cut(buffers.getBuffer(solid), floor, up, paintLine, false), light, OverlayTexture.NO_OVERLAY);
         body.renderToBuffer(pose, new Cut(buffers.getBuffer(glow), floor, up, paintLine, false), 15728640, OverlayTexture.NO_OVERLAY);
      }
      pose.popPose();
   }

   /** Lets through only what is below the print line (or only what is above it), squaring off what crosses it. */
   private static final class Cut implements VertexConsumer {
      private final VertexConsumer out;
      private final Vector3f floor, up;
      private final float edge;
      private final boolean below;
      private final float[][] v = new float[4][9];
      private final int[][] w = new int[4][3];
      private int n;

      Cut(VertexConsumer out, Vector3f floor, Vector3f up, float edge, boolean below) {
         this.out = out;
         this.floor = floor;
         this.up = up;
         this.edge = edge;
         this.below = below;
      }

      @Override
      public void addVertex(float x, float y, float z, int color, float u, float t, int overlay, int light, float nx, float ny, float nz) {
         float h = (x - floor.x) * up.x + (y - floor.y) * up.y + (z - floor.z) * up.z;
         v[n] = new float[]{x, y, z, u, t, nx, ny, nz, h};
         w[n] = new int[]{color, overlay, light};
         if (++n < 4) {
            return;
         }
         n = 0;
         boolean any = false;
         for (float[] k : v) {
            any |= below ? k[8] <= edge : k[8] >= edge;
         }
         if (!any) {
            return;
         }
         for (int i = 0; i < 4; i++) {
            float[] k = v[i];
            float over = below ? Math.max(0, k[8] - edge) : Math.min(0, k[8] - edge);
            out.addVertex(k[0] - up.x * over, k[1] - up.y * over, k[2] - up.z * over, w[i][0], k[3], k[4], w[i][1], w[i][2], k[5], k[6], k[7]);
         }
      }

      @Override
      public VertexConsumer addVertex(float x, float y, float z) {
         return this;
      }

      @Override
      public VertexConsumer setColor(int r, int g, int b, int a) {
         return this;
      }

      @Override
      public VertexConsumer setUv(float u, float t) {
         return this;
      }

      @Override
      public VertexConsumer setUv1(int u, int t) {
         return this;
      }

      @Override
      public VertexConsumer setUv2(int u, int t) {
         return this;
      }

      @Override
      public VertexConsumer setNormal(float x, float y, float z) {
         return this;
      }
   }
}
