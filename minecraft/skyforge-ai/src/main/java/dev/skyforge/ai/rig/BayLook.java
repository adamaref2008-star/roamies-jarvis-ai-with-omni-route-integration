package dev.skyforge.ai.rig;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.ai.care.Care;
import dev.skyforge.ai.care.RepairBay;
import dev.skyforge.ai.heart.ParkedSuit;
import dev.skyforge.client.Draw;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.blockentity.BlockEntityRenderer;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

/** The Repair Bay: four pylons with folding arms, a scan that finds the damage, torches that close it, and gauges for the iron and the suit. */
public class BayLook implements BlockEntityRenderer<RepairBay.Bay> {
   private static final int AMBER = 0xFFB04A, MINT = 0x6BFFB0, CYAN = 0x6FDCFF;
   private final ModelPart pylon = Arm.part(CubeListBuilder.create().texOffs(0, 32).addBox(-1.5F, 0, -1.5F, 3, 2, 3).texOffs(64, 32).addBox(-1, 2, -1, 2, 11, 2).texOffs(96, 32).addBox(-1.3F, 12.4F, -1.3F, 2.6F, 1.6F, 2.6F)
      .texOffs(96, 32).addBox(-0.5F, 3, 0.9F, 1, 8, 0.5F));

   @Override
   public AABB getRenderBoundingBox(RepairBay.Bay b) {
      return new AABB(b.getBlockPos()).inflate(1.5, 2.5, 1.5);
   }

   private static LivingEntity who(RepairBay.Bay b) {
      long now = b.getLevel().getGameTime();
      if (now - b.looked > 4 || now < b.looked) {
         b.looked = now;
         b.seen = b.getLevel().getEntitiesOfClass(LivingEntity.class, new AABB(b.getBlockPos()), e -> (e instanceof Player || e instanceof ParkedSuit) && e.blockPosition().equals(b.getBlockPos()) && SuitHelper.ARMOR != null && suited(e))
            .stream().findFirst().orElse(null);
      }
      return b.seen;
   }

   private static boolean suited(LivingEntity e) {
      for (var slot : SuitHelper.ARMOR) {
         if (SuitHelper.worn(e, slot) != null) {
            return true;
         }
      }
      return false;
   }

   @Override
   public void render(RepairBay.Bay b, float partial, PoseStack pose, MultiBufferSource buffers, int light, int overlay) {
      float time = b.getLevel().getGameTime() % 100000 + partial, step = Mth.clamp(time - b.last, 0, 2), ease = 1 - (float)Math.pow(0.8, step);
      if (!Gfx.mirroring) {
         b.last = time;
      }
      LivingEntity e = who(b);
      int iron = b.getBlockState().hasProperty(RepairBay.IRON) ? b.getBlockState().getValue(RepairBay.IRON) : 0, percent = e == null ? 0 : Care.percent(e);
      boolean free = e instanceof Player p && p.getAbilities().instabuild, work = e != null && percent < 100 && (iron > 0 || free);
      int glow = e == null ? iron > 0 ? AMBER : 0xFF6A4A : percent >= 100 ? MINT : work ? AMBER : 0xFF6A4A;
      b.open += ((e != null ? 1 : 0) - b.open) * ease * 0.6F;
      pose.pushPose();
      pose.translate(0.5, 0, 0.5);
      for (int i = 0; i < 4; i++) {
         pose.pushPose();
         pose.mulPose(Axis.YP.rotationDegrees(i * 90 + 45));
         pose.pushPose();
         pose.translate(0.64, 0.1, 0);
         pylon.render(pose, buffers.getBuffer(Arm.metal()), light, OverlayTexture.NO_OVERLAY);
         VertexConsumer lamp = Gfx.energy(buffers);
         for (int k = 0; k < 8; k++) {                                     // eight bars on each pylon, one for every iron ingot in the bay
            boolean full = iron > k * 4 + i;
            Draw.beam(lamp, pose, new Vec3(0.085, 0.2 + k * 0.066, -0.035), new Vec3(0.085, 0.2 + k * 0.066, 0.035), 0.035F, full ? AMBER : 0x3A4048, full ? 0.95F : 0.35F);
         }
         pose.translate(0, 0.9, 0);
         Draw.orb(lamp, pose, 0.045F + 0.015F * Mth.sin(time * 0.1F + i), glow, 0.95F);
         pose.popPose();
         // the arm hangs on the pylon, half the size of a cradle's
         float jab = work ? Math.max(0, Mth.sin(time * 0.3F + i * 1.7F)) : 0;
         float aim = 0.45F + 0.62F * (1 + Mth.sin(time * 0.06F + i * 1.57F));
         float wantR = Mth.lerp(b.open, 0.66F, (work ? 0.44F : 0.62F) - 0.1F * jab), wantY = Mth.lerp(b.open, 0.78F, e == null ? 0.8F : aim);
         b.reach[i] += (wantR - b.reach[i]) * ease;
         b.height[i] += (wantY - b.height[i]) * ease;
         float s = 0.5F;
         pose.pushPose();
         pose.translate(0, 0.22, 0);
         pose.scale(s, s, s);
         boolean torch = i % 2 == 0;
         Arm.draw(pose, buffers, light, 0.78F / s, b.reach[i] / s, (b.height[i] - 0.22F) / s, 0.35F * (1 - b.open) + 0.2F * b.open * Mth.sin(time * 0.11F + i), torch ? -1 : 0.5F + 0.5F * Mth.sin(time * (work ? 0.35F : 0.05F) + i),
            work ? time * 0.08F : 0.4F * i, false, glow, torch ? jab > 0.55F ? 1 : 0 : 0.5F);
         pose.popPose();
         if (torch && jab > 0.55F && !Gfx.mirroring && Gfx.inLevel() && !Minecraft.getInstance().isPaused() && b.getLevel().random.nextInt(5) == 0) {
            double a = -(i * 90 + 45) * Mth.DEG_TO_RAD;
            b.getLevel().addParticle(ParticleTypes.ELECTRIC_SPARK, b.getBlockPos().getX() + 0.5 + Math.cos(a) * 0.3, b.getBlockPos().getY() + b.height[i], b.getBlockPos().getZ() + 0.5 + Math.sin(a) * 0.3, Math.cos(a) * 0.4, 0.3, Math.sin(a) * 0.4);
         }
         pose.popPose();
      }
      VertexConsumer vc = Gfx.energy(buffers);
      Arm.ring(pose, vc, 0.2F, 0.40F, 0.42F, 4, Mth.PI / 4, 1, glow, 0.8F);
      Arm.ring(pose, vc, 0.2F, 0.26F, 0.275F, 32, time * (work ? 0.1F : 0.015F), 0.6F, glow, 0.7F);
      if (e != null) {
         // how whole the suit is, as a ring round the feet
         Arm.ring(pose, vc, 0.215F, 0.46F, 0.49F, 48, -Mth.HALF_PI, 1, 0x2A323C, 0.5F);
         Arm.ring(pose, vc, 0.22F, 0.46F, 0.49F, 48, -Mth.HALF_PI, Math.max(0.02F, percent / 100F), glow, 1);
      }
      if (work) {
         float h = 0.25F + 1.75F * (0.5F + 0.5F * Mth.sin(time * 0.09F));
         for (int i = 0; i < 3; i++) {
            Arm.ring(pose, vc, h - i * 0.05F * Mth.sign(Mth.cos(time * 0.09F)), 0.47F, 0.5F - i * 0.008F, 40, 0, 1, i == 0 ? 0xFFFFFF : CYAN, 0.8F - i * 0.25F);
         }
      }
      if ((e != null || iron == 0) && Minecraft.getInstance().player != null && Minecraft.getInstance().player.distanceToSqr(Vec3.atCenterOf(b.getBlockPos())) < 64) {
         pose.pushPose();
         pose.translate(0, e != null ? 2.45 : 1.25, 0);
         pose.mulPose(Minecraft.getInstance().getEntityRenderDispatcher().cameraOrientation());
         pose.scale(0.018F, -0.018F, 0.018F);
         String say = e == null ? "Needs iron" : percent >= 100 ? "Suit whole" : work ? "Repairing " + percent + "%" : "Out of iron, " + percent + "%";
         Font font = Minecraft.getInstance().font;
         font.drawInBatch(say, -font.width(say) / 2F, 0, 0xFF000000 | glow, false, pose.last().pose(), buffers, Font.DisplayMode.NORMAL, 0x60080C12, 15728880);
         pose.popPose();
      }
      pose.popPose();
   }
}
