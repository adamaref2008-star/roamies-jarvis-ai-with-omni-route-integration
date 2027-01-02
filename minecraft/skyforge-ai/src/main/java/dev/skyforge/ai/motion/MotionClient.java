package dev.skyforge.ai.motion;

import dev.skyforge.client.FlightController;
import dev.skyforge.registry.ModContent;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.entity.LivingEntityRenderer;
import net.minecraft.client.resources.PlayerSkin;
import net.minecraft.resources.ResourceLocation;
import net.neoforged.bus.api.EventPriority;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.client.event.ClientPlayerNetworkEvent;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.event.EntityRenderersEvent;
import net.neoforged.neoforge.client.event.RegisterGuiLayersEvent;
import net.neoforged.neoforge.client.event.RenderHandEvent;
import net.neoforged.neoforge.client.event.RenderLevelStageEvent;
import net.neoforged.neoforge.common.NeoForge;

/** Switches the animations on. */
public final class MotionClient {
   private MotionClient() {
   }

   public static void start(IEventBus bus) {
      Moves.start();
      bus.addListener((net.neoforged.fml.event.lifecycle.FMLClientSetupEvent e) -> e.enqueueWork(() -> {
         Flames.start();
         Fresh.start();
      }));
      dev.skyforge.ai.heart.HeartClient.start(bus);
      Blow.start();
      dev.skyforge.ai.gear.Running.airborne = FlightController::flying;
      bus.addListener((EntityRenderersEvent.RegisterRenderers e) -> e.registerEntityRenderer(dev.skyforge.ai.gear.Gear.GUARD.get(), dev.skyforge.ai.gear.GuardLook::new));
      bus.addListener((EntityRenderersEvent.RegisterRenderers e) -> e.registerEntityRenderer(dev.skyforge.ai.gear.Gear.DECOY.get(), dev.skyforge.ai.gear.GuardLook::new));
      net.neoforged.neoforge.common.NeoForge.EVENT_BUS.addListener((net.neoforged.neoforge.client.event.ClientTickEvent.Post e) -> Ribbon.tick());
      bus.addListener((EntityRenderersEvent.RegisterRenderers e) -> e.registerEntityRenderer(dev.skyforge.ai.arms.Guns.PLASMA.get(), Volley.Ball::new));
      // last, so ours is the one that stays
      bus.addListener(EventPriority.LOWEST, (EntityRenderersEvent.RegisterRenderers e) -> e.registerEntityRenderer(ModContent.MISSILE_ENTITY.get(), MissileRenderer::new));
      bus.addListener(EventPriority.LOWEST, MotionClient::layers);
      bus.addListener((RegisterGuiLayersEvent e) -> e.registerAboveAll(ResourceLocation.fromNamespaceAndPath("skyforge", "scan"), Scan::hud));
      bus.addListener((RegisterGuiLayersEvent e) -> e.registerAboveAll(ResourceLocation.fromNamespaceAndPath("skyforge", "nano_key"), dev.skyforge.ai.NanoKey::draw));
      NeoForge.EVENT_BUS.addListener(EventPriority.HIGHEST, (ClientTickEvent.Pre e) -> {
         dev.skyforge.ai.heart.HeartClient.tick(Minecraft.getInstance());
         dev.skyforge.ai.NanoKey.tick(Minecraft.getInstance());
      });
      bus.addListener((RegisterGuiLayersEvent e) -> e.registerAboveAll(ResourceLocation.fromNamespaceAndPath("skyforge", "sight"), dev.skyforge.ai.view.Sight::draw));
      bus.addListener((RegisterGuiLayersEvent e) -> e.registerAboveAll(ResourceLocation.fromNamespaceAndPath("skyforge", "warp"), dev.skyforge.ai.Trip::draw));
      NeoForge.EVENT_BUS.addListener(EventPriority.LOWEST, (ClientTickEvent.Post e) -> {
         Minecraft mc = Minecraft.getInstance();
         if (mc.player == null || mc.level == null || mc.isPaused()) {
            return;
         }
         if (!FlightController.flying(mc.player)) {
            Crash.clear();
         }
         Motion.tick(mc);
         dev.skyforge.ai.view.Sight.tick(mc);
         Arsenal.tick(mc);
         Shots.tick(mc);
         Scan.tick(mc);
         Weather.tick(mc);
         Hurt.tick(mc);
         Strider.tick(mc);
         Kit.tick(mc);
         Wings.tick(mc);
         GoliathLook.tick(mc);
         Sonic.tick(mc);
         SuitUp.tick(mc);
         Seam.tick(mc);
         Loom.tick(mc);
         Dress.tick(mc);
         ShoulderLook.tick(mc);
         Liquid.tick(mc);
         dev.skyforge.ai.Copilot.tick(mc);
      });
      // the frame carries its wearer a little way off the ground
      NeoForge.EVENT_BUS.addListener(EventPriority.LOWEST, (net.neoforged.neoforge.client.event.RenderPlayerEvent.Pre e) -> {
         e.getPoseStack().pushPose();
         e.getPoseStack().translate(0, dev.skyforge.client.gfx.Gfx.inLevel() ? GoliathLook.lift(e.getEntity(), e.getPartialTick()) : 0, 0);
      });
      NeoForge.EVENT_BUS.addListener(EventPriority.HIGHEST, (net.neoforged.neoforge.client.event.RenderPlayerEvent.Post e) -> e.getPoseStack().popPose());
      NeoForge.EVENT_BUS.addListener((net.neoforged.neoforge.client.event.CustomizeGuiOverlayEvent.Chat e) -> {
         if (dev.skyforge.ai.view.Visor.up()) {
            e.setPosY(e.getPosY() - 26);
         }
      });
      NeoForge.EVENT_BUS.addListener((net.neoforged.neoforge.client.event.ScreenEvent.Opening e) -> {
         if (e.getNewScreen() instanceof dev.skyforge.client.BeaconScreen) {
            e.setNewScreen(new dev.skyforge.ai.view.BeaconView());
         }
      });
      NeoForge.EVENT_BUS.addListener((RenderLevelStageEvent e) -> Shots.render(e));
      NeoForge.EVENT_BUS.addListener((net.neoforged.neoforge.client.event.ComputeFovModifierEvent e) -> Kit.view(e));
      NeoForge.EVENT_BUS.addListener((RenderLevelStageEvent e) -> {
         Minecraft mc = Minecraft.getInstance();
         if (e.getStage() == RenderLevelStageEvent.Stage.AFTER_ENTITIES && mc.player != null && mc.options.getCameraType().isFirstPerson() && mc.getCameraEntity() == mc.player
            && mc.getEntityRenderDispatcher().getRenderer(mc.player) instanceof net.minecraft.client.renderer.entity.player.PlayerRenderer r) {
            var all = mc.renderBuffers().bufferSource();
            Strider.own(e.getPoseStack(), all, mc.player, r.getModel(), e.getPartialTick().getGameTimeDeltaPartialTick(false));
            all.endLastBatch();
         }
         if (e.getStage() == RenderLevelStageEvent.Stage.AFTER_ENTITIES && mc.player != null) {
            Hover.draw(e.getPoseStack(), mc.renderBuffers().bufferSource(), e.getCamera(), e.getPartialTick().getGameTimeDeltaPartialTick(false));
         }
      });
      NeoForge.EVENT_BUS.addListener((net.neoforged.neoforge.client.event.RenderFrameEvent.Pre e) -> dev.skyforge.ai.view.Icons.frame());
      NeoForge.EVENT_BUS.addListener((ClientPlayerNetworkEvent.LoggingOut e) -> dev.skyforge.ai.view.Icons.clear());
      bus.addListener((net.neoforged.neoforge.client.event.RegisterClientReloadListenersEvent e) -> e.registerReloadListener(
         (net.minecraft.server.packs.resources.ResourceManagerReloadListener)k -> dev.skyforge.ai.view.Icons.clear()));
      NeoForge.EVENT_BUS.addListener((RenderLevelStageEvent e) -> dev.skyforge.ai.house.Drafts.draw(e));
      // after the suit's own glove, which calls the event off once it has drawn itself
      NeoForge.EVENT_BUS.addListener(EventPriority.LOWEST, true, net.neoforged.neoforge.client.event.RenderArmEvent.class, ArmLayer::own);
      NeoForge.EVENT_BUS.addListener((RenderHandEvent e) -> {
         if (Minecraft.getInstance().player != null && !FlightController.flying(Minecraft.getInstance().player)) {
            Hands.other(e); // in flight the suit's own second-hand code asks us instead
         }
      });
      NeoForge.EVENT_BUS.addListener((ClientPlayerNetworkEvent.LoggingOut e) -> {
         Motion.clear();
         Arsenal.clear();
         Weather.clear();
         Hurt.clear();
         Strider.clear();
         Kit.clear();
         Wings.clear();
         GoliathLook.clear();
         Sonic.clear();
         SuitUp.clear();
         Seam.clear();
         Loom.clear();
         Dress.clear();
         ShoulderLook.clear();
         Liquid.clear();
      });
   }

   @SuppressWarnings({"unchecked", "rawtypes"})
   private static void layers(EntityRenderersEvent.AddLayers e) {
      for (PlayerSkin.Model skin : e.getSkins()) {
         if (e.getSkin(skin) instanceof LivingEntityRenderer r) {
            r.addLayer(new ArmLayer(r));
            r.addLayer(new Weather(r));
            r.addLayer(new Kit(r));
            r.addLayer(new SuitUp(r));
            r.addLayer(new Loom(r));
            r.addLayer(new ShoulderLook(r));
         }
      }
   }
}
