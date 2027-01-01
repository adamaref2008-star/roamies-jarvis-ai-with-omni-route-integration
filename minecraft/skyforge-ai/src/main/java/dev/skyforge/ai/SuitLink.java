package dev.skyforge.ai;

import com.google.gson.JsonObject;
import com.mojang.brigadier.arguments.StringArgumentType;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import net.minecraft.client.Minecraft;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;
import dev.skyforge.ai.forge.ForgeClient;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.client.event.ClientChatEvent;
import net.neoforged.neoforge.client.event.ClientPlayerNetworkEvent;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.event.MovementInputUpdateEvent;
import net.neoforged.neoforge.client.event.RegisterClientCommandsEvent;
import net.neoforged.neoforge.common.NeoForge;

@Mod(value = "skyforge", dist = Dist.CLIENT)
public class SuitLink {
   static final String VERSION = "1.21.0";
   /** "jarvis, status" in the ordinary chat box goes to the assistant and not to the server. */
   private static final Pattern CALL = Pattern.compile("(?i)^\\s*(?:hey |ok |okay |yo )?(jarvis|ultron|friday|ev|e\\.v\\.?)(?:[\\s,:!?.]+.*|)$");

   public SuitLink(IEventBus bus, net.neoforged.fml.ModContainer container) {
      container.registerConfig(net.neoforged.fml.config.ModConfig.Type.CLIENT, dev.skyforge.ai.view.Look.SPEC, "skyforge-display.toml");
      ForgeClient.start(bus);
      dev.skyforge.ai.motion.MotionClient.start(bus);
      NanoPilot.start(bus);
      ForgeClient.answers = dev.skyforge.ai.Commands::answered;
      NeoForge.EVENT_BUS.addListener((ClientTickEvent.Post e) -> dev.skyforge.ai.Commands.tick());
      NeoForge.EVENT_BUS.addListener((MovementInputUpdateEvent e) -> Autopilot.steer(e));
      NeoForge.EVENT_BUS.addListener((ClientPlayerNetworkEvent.LoggingOut e) -> dev.skyforge.ai.Commands.leftWorld());
      NeoForge.EVENT_BUS.addListener(SuitLink::chat);
      NeoForge.EVENT_BUS.addListener((RegisterClientCommandsEvent e) -> e.getDispatcher().register(
         Commands.literal("suit").then(Commands.argument("message", StringArgumentType.greedyString()).executes(c -> {
            typed(StringArgumentType.getString(c, "message"));
            return 1;
         }))));
      Link.start();
      bus.addListener((net.neoforged.fml.event.lifecycle.FMLClientSetupEvent e) -> Updater.start());
      NeoForge.EVENT_BUS.addListener((ClientTickEvent.Post e) -> Updater.joined());
   }

   private static void chat(ClientChatEvent e) {
      Matcher m = CALL.matcher(e.getMessage());
      if (Link.up() && m.matches()) {
         e.setCanceled(true);
         typed(e.getMessage().strip());
      }
   }

   public static void typed(String text) {
      Minecraft mc = Minecraft.getInstance();
      if (mc.player == null) {
         return;
      }
      if (!Link.up()) {
         mc.player.displayClientMessage(Component.literal("Suit Link is off. Press SUIT in the assistant's window."), false);
         return;
      }
      mc.player.displayClientMessage(Component.literal("§7[You → " + Link.name + "] §f" + text), false);
      JsonObject o = new JsonObject();
      o.addProperty("t", "chat");
      o.addProperty("text", text);
      Link.send(o);
   }
}
